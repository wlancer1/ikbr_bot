import tempfile
import unittest

from ibkr_bot.models import PositionState
from ibkr_bot.state.sqlite_store import SQLiteStore


class StateTests(unittest.TestCase):
    def test_saves_and_loads_position_state(self):
        with tempfile.NamedTemporaryFile() as tmp:
            store = SQLiteStore(tmp.name)
            state = PositionState(
                active_contract="AAPL",
                position_side="long",
                position_size=2,
                entry_price=5000,
                current_stop=4900,
                highest_weekly_close_since_entry=5050,
                atr_at_entry=40,
            )

            store.save_position(state)
            loaded = store.load_position()

            self.assertEqual(loaded, state)

    def test_records_events(self):
        with tempfile.NamedTemporaryFile() as tmp:
            store = SQLiteStore(tmp.name)
            store.record_event("signal_generated", {"reason": "weekly_breakout"})

            events = store.list_events()

            self.assertEqual(events[0]["event_type"], "signal_generated")
            self.assertEqual(events[0]["payload"]["reason"], "weekly_breakout")


if __name__ == "__main__":
    unittest.main()
