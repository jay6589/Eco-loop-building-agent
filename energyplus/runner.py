"""Managed EnergyPlus runtime with telemetry and EMS actuator callbacks."""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path
from threading import Event, RLock, Thread
from typing import Any

from energyplus.types import ActuatorCommand, EnergyPlusPaths, TelemetrySnapshot


class EnergyPlusRunner:
    """Runs one EnergyPlus model and exposes a safe closed-loop control boundary.

    EnergyPlus invokes callbacks on its simulation thread. The runner only reads
    variables and writes queued actuator values in those callbacks, avoiding
    unsafe cross-thread use of the EnergyPlus state object.
    """

    _VARIABLES: dict[str, tuple[str, str]] = {
        "indoor_temperature_c": ("Zone Air Temperature", "{zone}"),
        "outdoor_temperature_c": ("Site Outdoor Air Drybulb Temperature", "Environment"),
        "relative_humidity_pct": ("Zone Air Relative Humidity", "{zone}"),
        "pmv": ("Zone Thermal Comfort Fanger Model PMV", "{zone}"),
        "cooling_load_kw": ("Zone Air System Sensible Cooling Rate", "{zone}"),
        "heating_load_kw": ("Zone Air System Sensible Heating Rate", "{zone}"),
        "electricity_kw": ("Facility Total Electricity Demand Rate", "Whole Building"),
    }

    def __init__(self, paths: EnergyPlusPaths, zone_name: str) -> None:
        self._paths = paths
        self._zone_name = zone_name
        self._lock = RLock()
        self._started = Event()
        self._stopped = Event()
        self._resume = Event()
        self._resume.set()
        self._stop_requested = Event()
        self._thread: Thread | None = None
        self._api: Any | None = None
        self._state: Any | None = None
        self._handles: dict[str, int] = {}
        self._actuator_handles: dict[tuple[str, str, str], int] = {}
        self._pending_commands: list[ActuatorCommand] = []
        self._latest = TelemetrySnapshot.empty()
        self._error: Exception | None = None

    @property
    def is_running(self) -> bool:
        return self._started.is_set() and not self._stopped.is_set()

    @property
    def latest_telemetry(self) -> TelemetrySnapshot:
        with self._lock:
            return self._latest

    @property
    def error(self) -> Exception | None:
        return self._error

    def start(self) -> None:
        """Validate inputs and launch EnergyPlus without blocking the API thread."""

        with self._lock:
            if self.is_running:
                raise RuntimeError("EnergyPlus is already running.")
            self._paths.validate()
            self._reset_runtime_state()
            self._thread = Thread(target=self._run, name="energyplus-simulation", daemon=True)
            self._thread.start()

    def pause(self) -> None:
        """Cooperatively pause at the next registered EnergyPlus callback."""

        if not self.is_running:
            raise RuntimeError("EnergyPlus is not running.")
        self._resume.clear()

    def resume(self) -> None:
        """Resume a callback-paused EnergyPlus simulation."""

        self._resume.set()

    def stop(self, timeout_seconds: float = 15.0) -> None:
        """Ask EnergyPlus to stop and wait a bounded period for its thread."""

        self._stop_requested.set()
        self._resume.set()
        if self._api is not None and self._state is not None:
            self._api.runtime.stop_simulation(self._state)
        if self._thread is not None:
            self._thread.join(timeout=timeout_seconds)
        if self._thread is not None and self._thread.is_alive():
            raise TimeoutError("EnergyPlus did not stop within the requested timeout.")

    def queue_actuator(self, command: ActuatorCommand) -> None:
        """Queue an EMS command for application in the HVAC manager callback."""

        with self._lock:
            self._pending_commands.append(command)

    def set_temperature_setpoint(self, temperature_c: float) -> None:
        """Queue a cooling setpoint actuator command for the configured zone."""

        self.queue_actuator(
            ActuatorCommand(
                component_type="Zone Temperature Control",
                control_type="Cooling Setpoint",
                actuator_key=self._zone_name,
                value=temperature_c,
            )
        )

    def _reset_runtime_state(self) -> None:
        self._started.clear()
        self._stopped.clear()
        self._stop_requested.clear()
        self._resume.set()
        self._handles.clear()
        self._actuator_handles.clear()
        self._pending_commands.clear()
        self._error = None

    def _run(self) -> None:
        try:
            self._api = self._load_api()
            self._state = self._api.state_manager.new_state()
            self._register_callbacks()
            self._started.set()
            self._paths.output_directory.mkdir(parents=True, exist_ok=True)
            arguments = [
                "-d",
                str(self._paths.output_directory),
                "-w",
                str(self._paths.weather_path),
                str(self._paths.idf_path),
            ]
            self._api.runtime.run_energyplus(self._state, arguments)
        except Exception as error:  # preserved for status reporting by the API adapter
            self._error = error
        finally:
            self._stopped.set()
            self._started.clear()
            if self._api is not None and self._state is not None:
                self._api.state_manager.delete_state(self._state)
            self._state = None

    def _load_api(self) -> Any:
        """Load pyenergyplus from the configured EnergyPlus distribution."""

        if self._paths.energyplus_home is not None:
            home = str(self._paths.energyplus_home)
            if home not in sys.path:
                sys.path.insert(0, home)
        try:
            from pyenergyplus.api import EnergyPlusAPI
        except ImportError as error:
            raise RuntimeError(
                "pyenergyplus was not found. Install EnergyPlus and set ECO_LOOP_ENERGYPLUS_HOME "
                "to its installation directory."
            ) from error
        return EnergyPlusAPI()

    def _register_callbacks(self) -> None:
        assert self._api is not None
        assert self._state is not None
        runtime = self._api.runtime
        runtime.callback_end_zone_timestep_after_zone_reporting(
            self._state, self._on_zone_timestep
        )
        runtime.callback_after_predictor_after_hvac_managers(
            self._state, self._on_hvac_managers
        )

    def _wait_if_paused_or_stop(self) -> bool:
        self._resume.wait()
        if self._stop_requested.is_set():
            assert self._api is not None and self._state is not None
            self._api.runtime.stop_simulation(self._state)
            return True
        return False

    def _on_zone_timestep(self, state: Any) -> None:
        if self._wait_if_paused_or_stop() or not self._api.exchange.api_data_fully_ready(state):
            return
        self._ensure_variable_handles(state)
        values = {
            field: self._read_variable(state, handle)
            for field, handle in self._handles.items()
        }
        # EnergyPlus reports W. Convert power metrics to kW for the application.
        for field in ("cooling_load_kw", "heating_load_kw", "electricity_kw"):
            if values[field] is not None:
                values[field] /= 1_000
        with self._lock:
            self._latest = replace(TelemetrySnapshot.empty(), **values)

    def _on_hvac_managers(self, state: Any) -> None:
        if self._wait_if_paused_or_stop():
            return
        with self._lock:
            commands, self._pending_commands = self._pending_commands, []
        for command in commands:
            handle = self._actuator_handle(state, command)
            if handle == -1:
                # Preserve the command: actuators are sometimes unavailable during warmup.
                self.queue_actuator(command)
                continue
            self._api.exchange.set_actuator_value(state, handle, command.value)

    def _ensure_variable_handles(self, state: Any) -> None:
        if self._handles:
            return
        for field, (variable_name, key_template) in self._VARIABLES.items():
            key = key_template.format(zone=self._zone_name)
            self._handles[field] = self._api.exchange.get_variable_handle(state, variable_name, key)

    def _read_variable(self, state: Any, handle: int) -> float | None:
        if handle == -1:
            return None
        return float(self._api.exchange.get_variable_value(state, handle))

    def _actuator_handle(self, state: Any, command: ActuatorCommand) -> int:
        key = (command.component_type, command.control_type, command.actuator_key)
        if key not in self._actuator_handles:
            self._actuator_handles[key] = self._api.exchange.get_actuator_handle(state, *key)
        return self._actuator_handles[key]
