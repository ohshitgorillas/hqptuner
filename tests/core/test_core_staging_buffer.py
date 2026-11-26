"""The staging buffer, built and filled by code in the ``core`` layer alone.

The buffer holds two buckets, ``live`` (Control-API edits keyed by live setting)
and ``http`` (persistent config fields keyed by field name), and a stage merges
into them the way ``dict.update`` does. These
cases build the buffer from ``hqptuner.core.pending`` with no app, no client and
no daemon, so nothing above ``core`` takes part in staging. The HTTP routes over
the same buffer are covered in ``tests/api/test_api_write.py``.
"""

from answered_reading import ENUMERATIONS, FIRST_INDEX, PCM_MODE, SECOND_INDEX

from hqptuner.core.pending import PendingStore
from hqptuner.core.readings import Readings
from hqptuner.engine.view import EngineView

#: A live setting and the bucket its first stage carries.
FIRST_LIVE_SETTING = "shaper"
FIRST_LIVE_BUCKET = {"value": "5"}

#: A second live setting, staged after the first.
SECOND_LIVE_SETTING = "filter"
SECOND_LIVE_BUCKET = {"value": "1"}

#: A persistent field staged twice, and the value each stage carries.
HTTP_FIELD = "title"
EARLIER_TITLE = "Opal"
LATER_TITLE = "Renamed"


def test_a_second_stage_in_core_keeps_the_live_edit_the_first_stage_made() -> None:
    store = PendingStore()
    store.stage(live={FIRST_LIVE_SETTING: FIRST_LIVE_BUCKET}, http={})
    store.stage(live={SECOND_LIVE_SETTING: SECOND_LIVE_BUCKET}, http={})
    assert store.live.get(FIRST_LIVE_SETTING) == FIRST_LIVE_BUCKET


def test_restaging_a_field_in_core_leaves_the_later_value_staged() -> None:
    store = PendingStore()
    store.stage(live={}, http={HTTP_FIELD: EARLIER_TITLE})
    store.stage(live={}, http={HTTP_FIELD: LATER_TITLE})
    assert store.http.get(HTTP_FIELD) == LATER_TITLE


#: A mode the Engine does not hold while it holds ``PCM_MODE``.
OTHER_MODE = "0"

#: A live edit the Engine reading does not hold, staged beside the mode so the buffer is not empty to begin with.
SHAPER_EDIT = {"value": "5"}


def pcm_engine() -> EngineView:
    """An Engine reading PCM loaded, its 1x filter at ``FIRST_INDEX`` and its Nx filter at ``SECOND_INDEX``."""
    readings = Readings()
    readings.take_engine(
        1, state={"mode": PCM_MODE, "filter1x": FIRST_INDEX, "filterNx": SECOND_INDEX}, enums=ENUMERATIONS
    )
    return EngineView.of(readings)


def test_staging_the_mode_the_engine_holds_with_another_edit_keeps_only_the_other_edit_in_the_core_buffer() -> None:
    store = PendingStore()
    store.stage(live={"mode": {"value": PCM_MODE}, "shaper": SHAPER_EDIT}, http={}, view=pcm_engine())
    assert store.live == {"shaper": SHAPER_EDIT}


def test_staging_a_mode_the_engine_does_not_hold_keeps_that_one_edit_in_the_core_buffer() -> None:
    store = PendingStore()
    store.stage(live={"mode": {"value": OTHER_MODE}}, http={}, view=pcm_engine())
    assert store.live == {"mode": {"value": OTHER_MODE}}


def test_staging_the_held_mode_after_another_keeps_only_the_other_edit_in_the_core_buffer() -> None:
    store = PendingStore()
    store.stage(live={"mode": {"value": OTHER_MODE}, "shaper": SHAPER_EDIT}, http={}, view=pcm_engine())
    store.stage(live={"mode": {"value": PCM_MODE}}, http={}, view=pcm_engine())
    assert store.live == {"shaper": SHAPER_EDIT}


def test_a_filter_edit_with_one_argument_that_differs_keeps_both_arguments_in_the_core_buffer() -> None:
    store = PendingStore()
    # 1x names the filter the Engine holds; Nx names the other one
    edit = {"value1x": FIRST_INDEX, "value": FIRST_INDEX}
    store.stage(live={"filter": edit}, http={}, view=pcm_engine())
    assert store.live == {"filter": edit}
