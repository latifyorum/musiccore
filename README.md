# musiccore

Shared pitch/scale helpers and a strict chord-text parser for **riffgen**, **bassgen** and **chordgen**.
No dependencies. Python 3.9+.

```bash
python -m pip install "musiccore @ git+https://github.com/latifyorum/musiccore.git@c9a6e071eccf5928128bd3f06e15d8339c0d10fe"
```

The three applications install this same Musiccore revision automatically. It includes the shared web UI, instrument samples, and MIDI ZIP export.

## Musiccore workspace

Install the applications into the same virtual environment, then start the workspace.
All three repositories are public. Installing from GitHub requires Git.

```bash
python -m pip install git+https://github.com/latifyorum/riffgen.git git+https://github.com/latifyorum/bassgen.git git+https://github.com/latifyorum/chordgen.git
musiccore-workspace
```

The launcher opens the workspace on `http://127.0.0.1:8767/workspace`.
Use the top buttons to switch apps, or use the handoff buttons in ChordGen to populate the RiffGen or BassGen form.

- **Space** or **Play** plays or stops the selected variation. Hover over **ⓘ** or focus it with the keyboard for a setting explanation. The language switch in the header applies to all three apps.
- To export several variations, open each one and click **☆** in the transport. **Starred MIDI** downloads the marked variations as separate MIDI files in one ZIP.
- To hear the three parts together, generate and select a variation in each app. Check **Play together** next to **Play** and start playback. The parts start together and play once at their own tempos. This mode uses ChordGen for the chord part and disables the separate piano accompaniment in RiffGen and BassGen. Use the ChordGen handoffs to start with the same chords and tempo.
- In the piano roll, click or tap an empty cell to add a note. Drag a note to change its pitch or timing. Right-click a note to remove it, or select it and use **Delete note** or **Delete**. Edits apply to the selected variation and are included in playback and MIDI exports. Download a MIDI file to keep the edits after closing the workspace.

![ChordGen in Musiccore workspace](docs/screenshots/chordgen.png)

![RiffGen in Musiccore workspace](docs/screenshots/riffgen.png)

![BassGen in Musiccore workspace](docs/screenshots/bassgen.png)

### Run from local checkouts

To test changes that span Musiccore and its three modules, install the four checkouts into the same virtual environment. Run these commands from their common parent directory.

```bash
python -m pip install "mido>=1.3"
python -m pip install --no-deps -e ./musiccore -e ./riffgen -e ./bassgen -e ./chordgen
musiccore-workspace
```

## Instrument preview

ChordGen previews use Salamander Grand Piano, RiffGen uses FreePats Clean Electric Guitar #1, and BassGen offers Swagbass electric bass and Meatbass acoustic double bass. Optional chord accompaniment uses the piano. The shared Web Audio player loads samples from the local server as needed. [Sample sources and licenses](musiccore/samples/ATTRIBUTION.md)

Set `MUSICCORE_PIANO_DIR` to replace the bundled piano with your own WAV samples. Name each file after its root MIDI note, for example `36.wav` (C2), `48.wav` (C3), `60.wav` (C4) and `72.wav` (C5). Each note uses the closest available sample.

```powershell
$env:MUSICCORE_PIANO_DIR = 'C:\path\to\piano-samples'
musiccore-workspace
```

The same setting applies when you run a single application. The apps read the samples from your machine at playback time.

## Chord text

```python
from musiccore.chords import parse_chords, format_chord

specs = parse_chords("Am7/E Cmaj7#11:2 G7(b9):0.5 F6/9")
format_chord(specs[0])              # 'Am7/E'
format_chord(specs[1], flats=True)  # 'Cmaj7#11:2'
```

A token is `ROOT [QUALITY] [/BASS] [:BARS]`. Tokens are separated by whitespace, `,` or `|`; `/` is never a separator.

| Part | Rule |
|---|---|
| Root | `A`-`G` (either case), optional `#`/`b` (`♯`/`♭` also work) |
| Quality | `""` (major), `m`, `dim`, `aug`, `sus2`, `sus4`, `5`, `6`, `m6`, `69`, `7`, `maj7`, `m7`, `m7b5`, `dim7`, `mmaj7`, `7sus4`, `7b5`, `7#5`, `9`, `m9`, `maj9`, `add9`, `madd9`, `7b9`, `7#9`, `maj7#11`, `11`, `m11`, `13` (`CHORD_QUALITIES`) |
| Aliases | `maj` `M` `min` `-` `min7` `-7` `M7` `Δ` `Δ7` `mM7` `mMaj7` `+` `°` `°7` `ø` `ø7` `sus` `7sus` `aug7` `+7` `M9` `min9` `-9` `min7b5` `m7-5` (`QUALITY_ALIASES`) |
| Spelling | Parentheses are dropped when balanced and non-empty (`C(add9)`, `Cm7(b5)`, `Cm(maj7)`); `♯`→`#`, `♭`→`b`; `6/9`→`69`. Long names starting with `maj` `min` `dim` `aug` `sus` `add` ignore case (`Maj7`, `MIN9`). A lone `M` (major) and `m` (minor) stay case-sensitive |
| Slash bass | `C/E`. Stored in `ChordSpec.bass`; `C/E` and `C` are different chords |
| Duration | `:N` bars, N a positive multiple of 0.25 (`:2`, `:0.5`, `:1.5`). Use a dot: `Am:1,5` is two tokens. Missing: the caller's `default_bars` |

An unknown quality or a bad duration is always a `ChordParseError` (a `ValueError`). There is no fallback to a major triad.

## API

```python
# musiccore.chords
CHORD_QUALITIES: dict[str, tuple[int, ...]]     # canonical quality -> intervals (9 stays 14, 13 stays 21)
QUALITY_ALIASES: dict[str, str]

@dataclass(frozen=True)
class ChordSpec:
    root: int                    # pitch class 0-11
    quality: str                 # key of CHORD_QUALITIES
    intervals: tuple[int, ...]
    bass: int | None = None
    bars: float = 1.0            # positive multiple of 0.25
    @property
    def tones(self) -> tuple[int, ...]    # pitch classes, root first; an outside slash bass is appended

def parse_chord(token: str, default_bars: float = 1.0) -> ChordSpec
def parse_chords(text: str, default_bars: float = 1.0) -> list[ChordSpec]
def format_chord(spec: ChordSpec, flats: bool = False, *, default_bars: float = 1.0) -> str

class ChordParseError(ValueError):
    code: str       # "bad_chord" | "bad_duration" | "no_chord_text"
    params: dict    # {"token": ...} for the first two
```

`parse_chord(format_chord(x)) == x` holds for every quality and root. `:N` is left off when `bars == default_bars`.

Error messages are English by default; callers that need another language translate from `code` and `params`
(riffgen maps them to its tr/en strings, bassgen to Turkish).

```python
# musiccore.pitch
SHARP_NAMES, FLAT_NAMES, MAJOR_SCALE, MINOR_SCALE, NOTE_LETTERS
def pc_name(pc: int, flats: bool = False) -> str
def pitch_name(pitch: int, flats: bool = False) -> str          # 60 -> "C4"
def pitch_class(letter: str, accidental: str = "") -> int
@dataclass(frozen=True) class Key:  tonic: int; mode: str       # .scale  .flats  str(key)
```
