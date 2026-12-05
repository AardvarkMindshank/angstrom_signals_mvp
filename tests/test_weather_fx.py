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


def test_the_grade_is_the_same_all_over_the_picture():
    """3 Dec 2026: an outline of the presenter, fixed or per frame, flickered at the hair. The grade has no edges."""
    import numpy as np

    sky = clear = np.zeros((40, 40), np.float32)
    frame = w.frames((40, 40), "changeable", "out", sky, clear, 25.0)        # changeable: no rain to tell apart
    out = frame(np.full((40, 40, 3), 200, np.uint8), 0.0).astype(int)
    assert (out[:, 0] == out[:, 39]).all()                  # left and right alike, whoever stands where


def test_every_regular_presenter_clip_gets_the_weather():
    """Each line a regular presenter can say, every weather, weekday and weekend, maps to a picture with a weather
    mask, including clips filmed in later packs listed outside the *_library.json files (5 Dec 2026: the captain's
    weekend welcome and story signpost went out without the rain)."""
    import daily_video as dv
    import weather_fx as wf

    missing = []
    for who in ("cap", "admiral", "cat", "cook", "deck", "mate", "nav", "rat"):
        for line in dv.SET_LINES:
            for n in (1, 2):
                if not wf.scene_for(f"{who}_{line}_{n}_1.mp4"):
                    missing.append(f"{who}_{line}_{n}")
    assert missing == []
