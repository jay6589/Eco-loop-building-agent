"""Safe IDF loading and input-file validation using eppy."""

from pathlib import Path
from typing import Any

from energyplus.types import EnergyPlusPaths


class EnergyPlusIDF:
    """Loads an IDF only when eppy is explicitly needed.

    Deferring the import keeps the API usable on dashboard-only deployments that
    do not have an EnergyPlus installation.
    """

    @staticmethod
    def load(idd_path: Path, idf_path: Path) -> Any:
        """Return an eppy IDF object after validating the IDD and IDF files."""

        if not idd_path.is_file():
            raise FileNotFoundError(f"EnergyPlus IDD file was not found: {idd_path}")
        if not idf_path.is_file():
            raise FileNotFoundError(f"EnergyPlus IDF file was not found: {idf_path}")

        try:
            from eppy.modeleditor import IDF
        except ImportError as error:
            raise RuntimeError(
                "eppy is unavailable. Install the project requirements before loading an IDF."
            ) from error

        IDF.setiddname(str(idd_path))
        return IDF(str(idf_path))

    @staticmethod
    def validate_paths(paths: EnergyPlusPaths) -> None:
        """Validate EnergyPlus inputs without importing eppy or running a model."""

        paths.validate()
