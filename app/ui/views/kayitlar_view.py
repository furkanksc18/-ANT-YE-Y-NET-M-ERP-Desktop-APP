from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Sequence


@dataclass
class KayitlarView:
    get_filter_start: Callable[[], str]
    get_filter_end: Callable[[], str]
    get_filter_worker: Callable[[], str]
    get_filter_site: Callable[[], str]

    clear_tree: Callable[[str], None]
    insert_tree_row: Callable[[str, Sequence], None]
    get_tree_rows: Callable[[str], list[Sequence]]

    get_current_tab_index: Callable[[], int]
    get_selected_ids: Callable[[str], list[int]]
    get_selected_single_id: Callable[[str], int | None]

    set_label_text: Callable[[str, str], None]

    ask_yes_no: Callable[[str, str], bool]
    show_warning: Callable[[str, str], None]
    show_error: Callable[[str, str], None]

    ask_save_path: Callable[[str], str]

    open_edit_yevmiye: Callable[[int], None]
    open_edit_odeme: Callable[[int], None]
    open_edit_harici_yevmiye: Callable[[int], None]
    open_edit_harici_is: Callable[[int], None]
    open_edit_calisan: Callable[[], None]
