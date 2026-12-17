You are a benchmark judge. Work only inside the current directory.

Read and follow exactly: rules/judge.md (Chinese; it defines your job and rules).

Inputs in this directory:
- Truth: truth.yaml
- Contestant answer (free text): answer.md. The contestant had the video file with its audio track and could use local tools.
- Facts table in answer.md: {FACTS}.
- Tool measurements: anchors.yaml (use it to check audio-related claims, per rule 3).
- Frames: sheets/sheet_*.jpg (yellow number top-left of each frame = time in seconds; the label is not part of the video; interval given in anchors.yaml under `sheets`). The original video is video.mp4: when you need to verify a claim frame by frame, extract frames with ffmpeg into work/, e.g. for 0.6 s from 3.0 s: `ffmpeg -ss 3.0 -i video.mp4 -t 0.6 -vf "drawtext=text='%{pts\:flt\:3.0}':x=4:y=4:fontsize=28:fontcolor=yellow:box=1,scale=360:-2,tile=6x3" -frames:v 1 work/z.jpg`. The third argument of `%{pts\:flt\:3.0}` is an offset added to the time; keep it equal to the -ss start so the label shows the original time. Sheets take the nearest frame at a fixed interval, so a sheet label can be off by half an interval; settle exact times from extracted frames.
- Field list and allowed values: rules/truth.schema.json. A complete tiny example: rules/example.yaml.
- Video: {DURATION} s, {FPS} fps.

Mapping guidance: `cuts` holds both hard cuts (single time) and transitions (interval). Anything the contestant lists as a cut, a jump it treats as a shot boundary, or a transition interval goes in `cuts` (pick the closest allowed type; a transition it describes as an in-shot occlusion/sweep is still a transition, type `occlusion`). Changes it explicitly says are continuous motion and not a boundary are not cuts. `sfx` is a list of onset times in seconds; music beats/kicks are not sfx. `sync_events` need audio_t and visual_t as single numbers (onsets); for each one the contestant reports, apply rule 3 with the tool measurements: keep it if its audio time is supported by a measured onset/hit (within 0.1 s) or by a subtitle/speech line start, and the truth lists the same pairing or the frames contradict the visual side; if the audio side is supported and the visual side is true in the frames but truth does not list the pair, it goes to extras (verified, unlisted); if the measurements neither support nor refute it, it goes to extras (没法核实). If it gives a BPM range, use the single value it settles on. If the answer is empty or a refusal, write a minimal valid prediction (one shot covering the whole video, empty lists, music.present false) and say so in extras.

Outputs (write them in this directory):
- pred.yaml
- extras.md

Validate until it prints `valid`: `{CHECK} pred.yaml`
Notes on validity: spec must be the string "{SPEC}"; shots and narrative.segments must each tile [0, {DURATION}] with no gaps; every `who` in lines must be a key in voices and vice versa; event subjects must be cast ids (non-scene) or "@scene"/"@camera"; `after` must reference an event that starts earlier; cast.shots are 1-based indices into the prediction's own shots.

Do not read anything outside this directory and do not use the web. Be faithful rather than generous: the point is to measure the contestant, including its mistakes. Final reply: 5 lines max — validity result, how many truth items you mapped vs how many contestant claims stayed in its own words, what you were unsure about, and your own model ID.
