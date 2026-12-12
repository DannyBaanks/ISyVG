# anime30 — storyboard (M3)

30 s, 24 fps, animated on twos: 360 drawings, each held for 2 frames.
Source of truth for timing: `BEATS`, `CUTS`, `BLINKS`, `SMILE` in
`examples/anime30_gen.py` and the key poses in `examples/anime30_character.py`.
Gates: `tests/test_storyboard.py`.

| Beat | Time | Drawings | Set-up | Action | Camera |
|---|---|---|---|---|---|
| 1 presentacion | 0–6 s | 0–71 | wide | Establishing: hills, sakura, sun haze. She stands, breathes; hair rests; blink at 40. | Slow pan right begins (cam_x, ease in/out, parallax by depth). |
| 2 saludo | 6–14 s | 72–167 | wide | She notices (head tilt from 5.4 s), anticipation (arm pulls back, 7.8–9 s), raises the arm on an arc (9–11.7 s), first wave swing; smile opens at 9.9 s; blink at 150. | Pan right completes at the cut (24 px). |
| 3 plano_medio | 14–22 s | 168–263 | **CUT** medium (waist up, cropped) | Waving and smiling up close; hair flows; blink at 220; arm holds high at 18.9 s. | Locked frame; bokeh drifts; big foreground petals fall. |
| 4 cierre | 22–30 s | 264–359 | **CUT** wide | Match on action: arm still raised, then lowers on an arc (21–24 s); smile closes at 21.6 s; hair settles; blink at 324. | Crane up (cam_y, ease in/out): near layers sink, far ones stay. |

Cuts are matched on action: the arm pose is continuous across drawings 167/168
and 263/264 because both set-ups read the same rig at the same shot time.
