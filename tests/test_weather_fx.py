import weather_fx as w


def test_clips_find_their_picture_and_scene():
    assert w.scene_for("deck_weather_stormy_1_1.mp4")[1]["kind"] == "out"
    assert w.scene_for("cook_sign_tides_1_2.mp4")[0] == "cookF"
    assert w.scene_for("neptune_welcome_1_1.mp4") is None        # no mask: left as it is


def test_only_bad_weather_dresses_the_clips():
    assert not w.wants("sunny") and not w.wants("fair") and w.wants("changeable") and w.wants("stormy")
    assert w.dress([{"who": "cap", "clip": "deck_welcome_1_1.mp4", "start": 0, "end": 3}], None, "fair", None) == []


def test_two_strikes_when_they_fit():
    assert w.flashes_for(6.0) == [1.4, 4.1]
    assert len(w.flashes_for(3.5)) == 1


def test_thunder_once_then_a_quiet_echo():
    f, labels = w.thunder_filters(9, [3.0, 5.7, 9.9])
    assert labels == ["[th0]", "[th1]"]
    assert "adelay=3000" in f[0] and f"volume={w.THUNDER_VOLUME}" in f[0]
    assert "lowpass" in f[1] and f"volume={w.ECHO_VOLUME}" in f[1] and "adelay=5700" in f[1]


def test_a_bright_spell_is_a_step_lighter():
    assert w.visual_level("stormy", "A bright spell in heavy weather for Bitcoin") == "rough"
    assert w.visual_level("rough", "a sunny break for the Nasdaq") == "changeable"
    assert w.visual_level("stormy", "Bitcoin slides again") == "stormy"


def test_a_clip_whose_sound_ends_early_does_not_hang(tmp_path):
    """3 Dec 2026: a sign-off whose sound ended before its picture left the effect waiting forever."""
    import shutil
    import subprocess

    import pytest

    if not shutil.which("ffmpeg"):
        pytest.skip("no ffmpeg")
    src = tmp_path / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x240:r=30:d=3", "-f", "lavfi",
                    "-i", "sine=d=0.5", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(src)], check=True)
    mask = sorted(w.MASKS.glob("*.png"))[0]
    out = w.apply(src, tmp_path / "out.mp4", "stormy", "win", mask, [0.5])
    assert out.exists()


def test_the_presenter_outline_comes_from_each_frame():
    """3 Dec 2026: a fixed outline showed its edge when the head moved. The grade now takes each frame's outline."""
    import numpy as np

    frame = w.frames((40, 40), "rough", "out", None, 25.0)
    a = np.full((40, 40, 3), 200, np.uint8)
    here, there = np.zeros((40, 40), np.float32), np.zeros((40, 40), np.float32)
    here[:, :20], there[:, 20:] = 1, 1                      # the presenter moved from the left half to the right
    left_then, left_now = frame(a, 0.0, here)[20, 5], frame(a, 0.04, there)[20, 5]
    assert left_then.mean() > left_now.mean()             # the left keeps its light only while he is there
    assert frame(a, 0.0, None).shape == (40, 40, 3)       # no model: everything graded alike
