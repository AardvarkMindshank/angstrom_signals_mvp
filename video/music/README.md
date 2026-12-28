# Video theme music

Put the theme track here as `theme.mp3`. It plays under the opening card (its start) and the closing card (its
end), below the voice. Record where it came from and its licence below.

| File | Source | Licence |
|---|---|---|
| theme.mp3 | "Chill Logo Design" by bombinsound, Pixabay (track 499531), chosen by the owner, 6 Nov 2026 | Pixabay Content License: free for commercial use, no attribution required |
| briefing_bed_sunny.mp3 | "1-Sunshine", Pixabay, chosen and graded 1 (most positive) by the owner, 20 Nov 2026 | Pixabay Content License |
| briefing_bed_fair.mp3 | "2-Springtime", Pixabay, graded 2 by the owner, 20 Nov 2026. In-app Outlook only: not in videos since 25 Dec 2026, when YouTube blocked a Short for it ("Springtime - RealMusic", claimed by HAAWK) | Pixabay Content License; the author and track number were not recorded |
| video_tracks/2-Fair.mp3 | "Fair Wind": our own, written for MarketNavi on 25 Dec 2026 (video/music/compose/fair_wind.py makes it), played by the FluidR3 instruments (Frank Wen, MIT licence) | Ours: no one else can register or claim it |
| briefing_bed_changeable.mp3 | "3-Cloudy" ("Cloudy" by Evgeny Bardyuzha), Pixabay, graded 3 by the owner, 20 Nov 2026. In-app Outlook only: not in videos since 28 Dec 2026, when YouTube blocked a Short for it (claimed by HAAWK) | Pixabay Content License |
| video_tracks/3-Changeable.mp3 | "Changeable Wind": our own, made for MarketNavi on 28 Dec 2026 (video/music/compose/changeable_wind.py makes it), in the style of the track it replaces; piano and vibraphone FluidR3 (Frank Wen, MIT licence) | Ours: no one else can register or claim it |
| briefing_bed_rough.mp3, video_tracks/4-Rough.mp3 | "Dark Ambient Cinematic Drone, Investigative Pulse, Minimalist Tension" by ovrsoull, Pixabay (track 454726), chosen by the owner 2 Dec 2026 to replace "4-Rainy" (the calmest of the five, out of step); starts at 0:28 with a 2 s fade-in, levelled with the others | Pixabay Content License |
| briefing_bed_stormy.mp3 | "5-Stormy", Pixabay, graded 5 (least positive) by the owner, 20 Nov 2026 | Pixabay Content License |
| training_1.mp3 | "Finance Money Trading Investment" by DeloSound, Pixabay (track 432219) | Pixabay Content License |
| training_2.mp3 | "Finance Money Trading Investment" by DeloSound, Pixabay (track 413270) | Pixabay Content License |
| training_3.mp3 | "Money Finance Trading Investment Music" by MFCC, Pixabay (track 337468) | Pixabay Content License |
| training_4.mp3 | "Finance Trading Investment Money Music" by MFCC, Pixabay (track 300455) | Pixabay Content License |

The four training tracks were chosen by the owner, 5 Dec 2026, one per series (video/training/series.json): loud under
the opening and the cards, right down under the tour, each track's own ending under the close.

| File | Source | Licence |
|---|---|---|
| thunder.mp3 | "Thunder Strike" by Universfield, Pixabay (sound effect 124463), chosen by the owner, 2 Dec 2026; first 4.6 s kept, faded from 2.8 s, levelled | Pixabay Content License |

## Morning briefing

The 🎧 morning briefing (briefing_audio.py) uses `theme.mp3` at its start and end. An optional quiet music bed
under the voice goes here as `briefing_bed.mp3` (looped, at about 8% volume). Record its source and licence above.
Or one bed per morning's weather, picked from the markets' mood: `briefing_bed_sunny.mp3`, `briefing_bed_fair.mp3`,
`briefing_bed_changeable.mp3`, `briefing_bed_rough.mp3`, `briefing_bed_stormy.mp3` (briefing.weather).

The weather track plays the whole briefing: loud on its own for the opening, dipping well under the voice, and
swelling back for the close (briefing_audio.mix_command). Stored as mono 96 kbps copies of the owner's files.
