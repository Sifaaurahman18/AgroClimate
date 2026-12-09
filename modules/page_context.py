from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd


@dataclass(frozen=True)
class PageContext:
    df: pd.DataFrame
    year_df: pd.DataFrame
    first_date: date
    last_date: date
    available_variables: list[str]
    analysis_year: int
    location_label: str
    data_source: str
    selected_crop: str
    latitude: float | None
    longitude: float | None
    coordinate_level: str | None
