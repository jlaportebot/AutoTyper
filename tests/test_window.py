"""Regression tests for window placement, keyboard access and session error paths."""

import os
import tempfile
import unittest
from unittest import mock

from autotyper import window
from autotyper.engine import Typist
from autotyper.input_factory import session_warning
from autotyper.keys import KEY_F9
from autotyper.settings import load_settings, save_settings, settings_path
from tests import test_engine, test_gui

SCREEN = (1280, 800)


class Geometry(unittest.TestCase):
    def test_parses_a_tk_geometry_string(self):
        self.assertEqual(window.parse_geometry("600x750+-8+30"), (600, 750, -8, 30))

    def test_unreadable_geometry_is_reported_as_none(self):
        self.assertIsNone(window.parse_geometry("nonsense"))

    def test_window_hanging_off_the_screen_is_pulled_back(self):
        self.assertEqual(window.clamp_geometry("600x750+957+622", SCREEN), "600x750+680+50")

    def test_frame_drift_is_corrected_so_the_contents_do_not_creep(self):
        root = mock.Mock()
        root.winfo_rootx.return_value, root.winfo_rooty.return_value = 41, 60
        window.move_client_to(root, "600x700+40+40")
        root.geometry.assert_called_once_with("+39+20")

    def test_oversized_window_is_shrunk_to_the_screen(self):
        self.assertEqual(window.clamp_geometry("1400x900+5+5", SCREEN), "1280x800+0+0")

    def test_window_on_another_monitor_is_left_where_it_was(self):
        self.assertEqual(window.clamp_geometry("600x750+-900+40", SCREEN), "600x750+-900+40")

    def test_dpi_scale_grows_but_never_shrinks(self):
        root = mock.Mock()
        for pixels_per_inch, scale in ((144, 1.5), (96, 1.0), (72, 1.0)):
            root.winfo_fpixels.return_value = pixels_per_inch
            self.assertEqual(window.dpi_scale(root), scale)

    def test_remap_withdraws_before_changing_the_border(self):
        root = mock.Mock()
        window.remap(root, "300x128+1+2", borderless=True)
        names = [call[0] for call in root.method_calls]
        self.assertLess(names.index("withdraw"), names.index("overrideredirect"))
        self.assertLess(names.index("overrideredirect"), names.index("deiconify"))

    def test_remap_shows_a_window_the_window_manager_left_unmapped(self):
        root = mock.Mock()
        root.state.return_value = "iconic"
        window.remap(root, "300x128+1+2", borderless=True)
        root.state.assert_called_with("normal")


class WaylandWarning(unittest.TestCase):
    def test_native_wayland_session_is_explained(self):
        with mock.patch("sys.platform", "linux"):
            warning = session_warning({"XDG_SESSION_TYPE": "wayland"})
        self.assertIn("Wayland", warning)

    def test_x11_and_other_systems_have_no_warning(self):
        with mock.patch("sys.platform", "linux"):
            self.assertEqual(session_warning({"XDG_SESSION_TYPE": "x11"}), "")
        with mock.patch("sys.platform", "win32"):
            self.assertEqual(session_warning({"WAYLAND_DISPLAY": "wayland-0"}), "")


class AtomicSave(unittest.TestCase):
    def test_interrupted_write_keeps_the_previous_settings(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch(
            "autotyper.settings.config_base_dir", return_value=folder
        ):
            save_settings({"wpm": 90})
            with mock.patch("os.replace", side_effect=OSError("disk full")):
                save_settings({"wpm": 40})
            self.assertEqual(load_settings()["wpm"], 90)
            self.assertEqual(os.listdir(os.path.dirname(settings_path())), ["settings.json"])


class ClosedTargetBackend(test_engine.FakeBackend):
    def window_exists(self, _handle):
        return False


class EngineErrorPaths(unittest.TestCase):
    def test_f9_pauses_during_the_resume_countdown(self):
        backend = test_engine.FakeBackend()
        typist = Typist(backend, [("a", 0)], sleep=backend.sleep)
        backend.keys.add(KEY_F9)
        self.assertTrue(typist._countdown())
        self.assertTrue(typist.paused)

    def test_closed_target_is_named_as_the_reason(self):
        backend = ClosedTargetBackend()
        backend.fg = test_engine.OTHER
        typist = Typist(backend, [("a", 0)], target=test_engine.TARGET, sleep=backend.sleep)
        self.assertFalse(typist._type_next())
        self.assertIn("closed", typist.pause_reason)
        self.assertEqual(backend.out, [])


@unittest.skipUnless(test_gui.HAS_DISPLAY, "needs a display")
class Interface(unittest.TestCase):
    setUp = test_gui.UserInterface.setUp
    tearDown = test_gui.UserInterface.tearDown

    def test_main_window_returns_to_where_it_was(self):
        self.app.root.geometry("600x700+40+30")
        self.app.update()
        before = window.client_geometry(self.app.root)
        self.app.state["spot"] = (5, 5)
        self.app.show_mini()
        self.app.update()
        self.app.show_main()
        self.app.update()
        self.assertEqual(window.client_geometry(self.app.root), before)

    def test_closed_target_is_not_clicked(self):
        self.backend.window_exists = lambda _handle: False
        typist = mock.Mock(stopped=False)
        self.app.state.update(spot=(1, 2), handle=test_gui.TARGET)
        with mock.patch.object(self.app, "_countdown", return_value=True):
            self.app._worker(typist, 0)
        self.assertEqual(self.backend.clicks, [])
        typist.abort.assert_called_once_with()
        self.assertIn("closed", self.app.events.get_nowait()[1])

    def test_countdown_resets_the_pause_button(self):
        self.app._apply_state("paused", "Paused")
        self.app._apply_state("countdown", "3")
        self.assertEqual(self.app.mini_pause.cget("text"), "Pause")

    def test_unreadable_file_is_reported(self):
        with mock.patch("tkinter.filedialog.askopenfilename", return_value=self.config_dir.name):
            self.app.open_file()
        self.assertIn("Could not open", self.app.message_label.cget("text"))

    def test_buttons_are_reachable_and_usable_from_the_keyboard(self):
        button = self.app.format_button
        self.assertEqual(str(button.cget("takefocus")), "1")
        self.assertTrue(button.bind("<space>"))
        self.assertTrue(button.bind("<Return>"))
        button.set(enabled=False)
        self.assertEqual(str(button.cget("takefocus")), "0")

    def test_tool_buttons_take_focus_left_to_right(self):
        order = [
            child.cget("text")
            for child in self.app.format_button.master.winfo_children()
            if isinstance(child, type(self.app.format_button))
        ]
        stacked = self.app.root.tk.call("winfo", "children", str(self.app.format_button.master))
        texts = [self.app.root.nametowidget(name).cget("text") for name in stacked]
        self.assertEqual(texts[-3:], ["Formatting on", "Open", "Clear"], order)

    def test_go_button_stays_visible_in_a_short_window(self):
        self.app.root.minsize(1, 1)
        self.app.root.geometry("600x600")
        self.app.update()
        button = self.app.go_button
        bottom = button.winfo_rooty() + button.winfo_height()
        self.assertLessEqual(bottom, self.app.root.winfo_rooty() + 600)
        self.assertGreater(button.winfo_height(), 20)


if __name__ == "__main__":
    unittest.main()
