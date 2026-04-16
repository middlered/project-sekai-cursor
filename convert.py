import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from zipfile import ZipFile

LEGACY_STATES = ["default", "button", "button_active", "input", "input_focus"]

OUTPUT_STATES = [
    "default",
    "auto",
    "pointer",
    "up_arrow",
    "person",
    "pin",
    "button",
    "button_active",
    "text",
    "input",
    "input_focus",
    "vertical_text",
    "help",
    "progress",
    "wait",
    "crosshair",
    "move",
    "all_scroll",
    "not_allowed",
    "no_drop",
    "ew_resize",
    "ns_resize",
    "nesw_resize",
    "nwse_resize",
    "col_resize",
    "row_resize",
    "e_resize",
    "w_resize",
    "n_resize",
    "s_resize",
    "ne_resize",
    "nw_resize",
    "se_resize",
    "sw_resize",
    "alias",
    "copy",
    "context_menu",
    "cell",
    "grab",
    "grabbing",
]

SOURCE_KEYWORDS = {
    "normal": ["normal", "default", "arrow"],
    "help": ["help"],
    "working": ["working", "appstarting"],
    "busy": ["busy", "wait"],
    "precision": ["precision", "crosshair", "cross"],
    "text": ["text", "ibeam"],
    "handwriting": ["handwriting", "pen"],
    "unavailable": ["unavailable", "forbidden"],
    "vertical": ["vertical", "sizens", "ns"],
    "horizontal": ["horizontal", "sizewe", "ew"],
    "diagonal1": ["diagonal1", "sizenwse", "nwse"],
    "diagonal2": ["diagonal2", "sizenesw", "nesw"],
    "move": ["move", "sizeall", "allscroll"],
    "alternate": ["alternate", "alias", "copy"],
    "link": ["link", "pointer"],
    "person": ["person", "contextmenu"],
    "pin": ["pin", "grabbing", "grab"],
}

SOURCE_TO_STATES = {
    "normal": ["default", "auto"],
    "help": ["help"],
    "working": ["progress", "wait"],
    "busy": ["wait", "progress"],
    "precision": ["crosshair"],
    "text": ["text", "input", "input_focus"],
    "handwriting": ["text"],
    "unavailable": ["not_allowed", "no_drop"],
    "vertical": ["ns_resize", "row_resize", "n_resize", "s_resize"],
    "horizontal": ["ew_resize", "col_resize", "e_resize", "w_resize"],
    "diagonal1": ["nwse_resize", "nw_resize", "se_resize"],
    "diagonal2": ["nesw_resize", "ne_resize", "sw_resize"],
    "move": ["move", "all_scroll"],
    "alternate": ["up_arrow"],
    "link": ["pointer", "button"],
    "person": ["person"],
    "pin": ["pin"],
}

STATE_FALLBACKS = {
    "default": ["default", "auto", "pointer", "text"],
    "auto": ["auto", "default", "pointer"],
    "pointer": ["pointer", "button", "default"],
    "up_arrow": ["up_arrow", "default", "auto"],
    "person": ["person", "pointer", "default"],
    "pin": ["pin", "pointer", "default"],
    "button": ["button", "pointer", "default"],
    "button_active": ["button_active", "progress", "pointer", "default"],
    "text": ["text", "input", "default"],
    "input": ["input", "text", "default"],
    "input_focus": ["input_focus", "input", "text", "default"],
    "vertical_text": ["vertical_text", "text", "input", "default"],
    "help": ["help", "default"],
    "progress": ["progress", "wait", "default"],
    "wait": ["wait", "progress", "default"],
    "crosshair": ["crosshair", "default"],
    "move": ["move", "all_scroll", "default"],
    "all_scroll": ["all_scroll", "move", "default"],
    "not_allowed": ["not_allowed", "no_drop", "default"],
    "no_drop": ["no_drop", "not_allowed", "default"],
    "ew_resize": ["ew_resize", "col_resize", "move", "default"],
    "col_resize": ["col_resize", "ew_resize", "move", "default"],
    "ns_resize": ["ns_resize", "row_resize", "move", "default"],
    "row_resize": ["row_resize", "ns_resize", "move", "default"],
    "nwse_resize": ["nwse_resize", "move", "default"],
    "nesw_resize": ["nesw_resize", "move", "default"],
    "e_resize": ["e_resize", "ew_resize", "col_resize", "move", "default"],
    "w_resize": ["w_resize", "ew_resize", "col_resize", "move", "default"],
    "n_resize": ["n_resize", "ns_resize", "row_resize", "move", "default"],
    "s_resize": ["s_resize", "ns_resize", "row_resize", "move", "default"],
    "ne_resize": ["ne_resize", "nesw_resize", "move", "default"],
    "sw_resize": ["sw_resize", "nesw_resize", "move", "default"],
    "nw_resize": ["nw_resize", "nwse_resize", "move", "default"],
    "se_resize": ["se_resize", "nwse_resize", "move", "default"],
    "alias": ["alias", "copy", "pointer", "default"],
    "copy": ["copy", "alias", "pointer", "default"],
    "context_menu": ["context_menu", "pointer", "default"],
    "cell": ["cell", "pointer", "default"],
    "grab": ["grab", "pointer", "default"],
    "grabbing": ["grabbing", "grab", "pointer", "default"],
}

HOTSPOTS = {state: [2, 2] for state in OUTPUT_STATES}
for state in [
    "pointer",
    "up_arrow",
    "person",
    "pin",
    "button",
    "button_active",
    "alias",
    "copy",
    "context_menu",
    "cell",
    "grab",
    "grabbing",
    "not_allowed",
    "no_drop",
]:
    HOTSPOTS[state] = [6, 2]

for state in ["text", "input", "input_focus", "vertical_text"]:
    HOTSPOTS[state] = [10, 16]

for state in [
    "crosshair",
    "move",
    "all_scroll",
    "ew_resize",
    "ns_resize",
    "nesw_resize",
    "nwse_resize",
    "col_resize",
    "row_resize",
    "e_resize",
    "w_resize",
    "n_resize",
    "s_resize",
    "ne_resize",
    "nw_resize",
    "se_resize",
    "sw_resize",
]:
    HOTSPOTS[state] = [16, 16]


@dataclass
class ThemeResult:
    theme_id: str
    label: str
    states: Dict[str, str]
    source_zip: str
    failed_files: List[str]


def slugify(text: str) -> str:
    lowered = text.lower().strip()
    normalized = []
    for ch in lowered:
        if ch.isalnum():
            normalized.append(ch)
        else:
            normalized.append("-")
    slug = "".join(normalized)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-")


def unique_path(base_path: Path) -> Path:
    if not base_path.exists():
        return base_path

    suffix = base_path.suffix
    stem = base_path.stem
    parent = base_path.parent
    index = 1

    while True:
        candidate = parent / f"{stem}_{index}{suffix}"
        if not candidate.exists():
            return candidate
        index += 1


def theme_from_zip_name(zip_name: str) -> Tuple[str, str]:
    stem = Path(zip_name).stem
    label = stem
    cleaned = stem.lower()

    replacements = [
        "animated cursor",
        "static cursor",
        "cursor animation",
        "cursor static",
        "ani file-animation",
        "cur file-static",
        "animation",
        "animated",
        "static",
        "cursor",
        "file",
    ]

    for item in replacements:
        cleaned = cleaned.replace(item, " ")

    cleaned = " ".join(cleaned.split())
    theme_id = slugify(cleaned if cleaned else stem)

    if not theme_id:
        theme_id = slugify(stem)

    friendly = " ".join(part.capitalize() for part in theme_id.split("-"))
    return theme_id, friendly or label


def detect_source_key(file_stem: str) -> Optional[str]:
    name = slugify(file_stem).replace("-", "")
    for source_key, words in SOURCE_KEYWORDS.items():
        if any(word in name for word in words):
            return source_key
    return None


def run_command(
    command: List[str],
    cwd: Optional[Path] = None,
    env: Optional[Dict[str, str]] = None,
) -> subprocess.CompletedProcess:
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        cwd=str(cwd) if cwd else None,
        env=env,
    )


def build_magick_env(magick_bin: str) -> Dict[str, str]:
    return os.environ.copy()


def run_magick(magick_bin: str, args: List[str], cwd: Optional[Path] = None) -> subprocess.CompletedProcess:
    env = build_magick_env(magick_bin)
    return run_command([magick_bin, *args], cwd=cwd, env=env)


def cursor_blob_to_ico(cursor_blob: bytes) -> bytes:
    if len(cursor_blob) < 6:
        raise ValueError("cursor blob is too small")

    patched = bytearray(cursor_blob)
    if patched[0:2] != b"\x00\x00":
        raise ValueError("invalid cursor/icon header")

    cursor_or_icon_type = bytes(patched[2:4])
    if cursor_or_icon_type == b"\x02\x00":
        patched[2:4] = b"\x01\x00"
    elif cursor_or_icon_type != b"\x01\x00":
        raise ValueError("unsupported image type header")

    return bytes(patched)


def convert_cur_to_png(
    magick_bin: str,
    src: Path,
    dst: Path,
    work_dir: Path,
) -> Tuple[bool, str]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    try:
        ico_blob = cursor_blob_to_ico(src.read_bytes())
    except Exception as exc:
        return False, str(exc)

    temp_ico = unique_path(work_dir / f"{slugify(src.stem) or 'cursor'}.ico")
    temp_ico.write_bytes(ico_blob)

    result = run_magick(
        magick_bin,
        [f"{temp_ico}[0]", "-alpha", "on", str(dst)],
    )
    if result.returncode == 0 and dst.exists():
        return True, ""

    # Fallback without frame selector in case IM policy blocks [0] syntax.
    result2 = run_magick(
        magick_bin,
        [str(temp_ico), "-alpha", "on", str(dst)],
    )
    if result2.returncode == 0 and dst.exists():
        return True, ""

    err_text = "\n".join(
        part.strip()
        for part in [result.stderr, result.stdout, result2.stderr, result2.stdout]
        if part and part.strip()
    )
    return False, err_text or "unknown error"


def iter_riff_chunks(data: bytes, start: int, end: int):
    cursor = start
    while cursor + 8 <= end:
        chunk_id = data[cursor:cursor + 4]
        chunk_size = struct.unpack_from("<I", data, cursor + 4)[0]
        payload_start = cursor + 8
        payload_end = min(payload_start + chunk_size, end)
        yield chunk_id, payload_start, payload_end
        cursor = payload_start + chunk_size + (chunk_size % 2)


def collect_icon_chunks(data: bytes, start: int, end: int, icons: List[bytes]) -> None:
    for chunk_id, payload_start, payload_end in iter_riff_chunks(data, start, end):
        if chunk_id == b"icon":
            icons.append(data[payload_start:payload_end])
            continue

        if chunk_id == b"LIST" and payload_start + 4 <= payload_end:
            collect_icon_chunks(data, payload_start + 4, payload_end, icons)


def parse_ani_frames(src: Path) -> Tuple[List[bytes], float]:
    data = src.read_bytes()
    if len(data) < 12 or data[0:4] != b"RIFF" or data[8:12] != b"ACON":
        raise ValueError("invalid ANI file")

    icons: List[bytes] = []
    seq: List[int] = []
    rates: List[int] = []
    default_jif_rate = 6

    for chunk_id, payload_start, payload_end in iter_riff_chunks(data, 12, len(data)):
        if chunk_id == b"anih" and payload_end - payload_start >= 36:
            fields = struct.unpack_from("<9I", data, payload_start)
            if fields[7] > 0:
                default_jif_rate = fields[7]
            continue

        if chunk_id == b"rate":
            count = (payload_end - payload_start) // 4
            if count > 0:
                rates = list(struct.unpack_from(f"<{count}I", data, payload_start))
            continue

        if chunk_id == b"seq ":
            count = (payload_end - payload_start) // 4
            if count > 0:
                seq = list(struct.unpack_from(f"<{count}I", data, payload_start))
            continue

        if chunk_id == b"icon":
            icons.append(data[payload_start:payload_end])
            continue

        if chunk_id == b"LIST" and payload_start + 4 <= payload_end:
            collect_icon_chunks(data, payload_start + 4, payload_end, icons)

    if not icons:
        raise ValueError("ANI does not contain icon chunks")

    if seq and all(0 <= index < len(icons) for index in seq):
        ordered_icons = [icons[index] for index in seq]
    else:
        ordered_icons = icons

    if rates:
        valid_rates = [value for value in rates if value > 0]
        if valid_rates:
            default_jif_rate = int(round(sum(valid_rates) / len(valid_rates)))

    fps = max(1.0, min(60.0, 60.0 / max(1, default_jif_rate)))
    return ordered_icons, fps


def convert_icon_blob_to_png(
    magick_bin: str,
    blob: bytes,
    frame_png: Path,
    frame_dir: Path,
    index: int,
) -> Tuple[bool, str]:
    try:
        ico_blob = cursor_blob_to_ico(blob)
    except Exception as exc:
        return False, str(exc)

    temp_ico = frame_dir / f"frame_src_{index:04d}.ico"
    temp_ico.write_bytes(ico_blob)

    result = run_magick(
        magick_bin,
        [f"{temp_ico}[0]", "-alpha", "on", str(frame_png)],
        cwd=frame_dir,
    )
    if result.returncode == 0 and frame_png.exists():
        return True, ""

    result2 = run_magick(
        magick_bin,
        [str(temp_ico), "-alpha", "on", str(frame_png)],
        cwd=frame_dir,
    )
    if result2.returncode == 0 and frame_png.exists():
        return True, ""

    err_text = "\n".join(
        part.strip()
        for part in [result.stderr, result.stdout, result2.stderr, result2.stdout]
        if part and part.strip()
    )
    return False, err_text or "unknown error"


def convert_ani_to_webp(
    magick_bin: str,
    src: Path,
    dst: Path,
    work_dir: Path,
) -> Tuple[bool, str]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    try:
        icon_frames, fps = parse_ani_frames(src)
    except Exception as exc:
        return False, str(exc)

    if not icon_frames:
        return False, "ANI has no frames"

    frame_dir = unique_path(work_dir / f"{slugify(src.stem) or 'cursor'}_frames")
    frame_dir.mkdir(parents=True, exist_ok=True)

    frame_pngs: List[Path] = []
    convert_errors: List[str] = []

    for index, frame_blob in enumerate(icon_frames):
        frame_png = frame_dir / f"frame_{len(frame_pngs):04d}.png"
        ok, err = convert_icon_blob_to_png(magick_bin, frame_blob, frame_png, frame_dir, index)
        if ok:
            frame_pngs.append(frame_png)
        else:
            convert_errors.append(f"frame {index}: {err}")

    if not frame_pngs:
        return False, "; ".join(convert_errors) if convert_errors else "no valid ANI frames"

    delay = max(1, int(round(100.0 / max(1.0, fps))))
    args = [
        "-delay",
        str(delay),
        "-loop",
        "0",
        "-define",
        "webp:lossless=true",
        "-quality",
        "80",
        *[str(path) for path in frame_pngs],
        str(dst),
    ]

    result = run_magick(magick_bin, args, cwd=frame_dir)
    if result.returncode == 0 and dst.exists():
        return True, ""

    err_text = "\n".join(
        part.strip()
        for part in [result.stderr, result.stdout]
        if part and part.strip()
    )
    if convert_errors:
        err_text = (err_text + "\n" if err_text else "") + "; ".join(convert_errors)
    return False, err_text or "unknown error"


def pick_candidate(
    candidates: Dict[str, List[Path]],
    converted_all: List[Path],
    state: str,
) -> Optional[Path]:
    fallback_chain = STATE_FALLBACKS.get(state, [state, "default", "pointer", "text"])
    for fallback_state in fallback_chain:
        if candidates.get(fallback_state):
            return candidates[fallback_state][0]
    return converted_all[0] if converted_all else None


def extract_zip(src_zip: Path, dst_dir: Path) -> None:
    dst_dir.mkdir(parents=True, exist_ok=True)
    with ZipFile(src_zip, "r") as zf:
        zf.extractall(dst_dir)


def process_static_zip(
    zip_path: Path,
    temp_dir: Path,
    out_static_root: Path,
    magick_bin: str,
) -> ThemeResult:
    theme_id, label = theme_from_zip_name(zip_path.name)
    extract_dir = temp_dir / "extract_static" / theme_id
    work_dir = temp_dir / "work_static" / theme_id
    out_theme_dir = out_static_root / theme_id

    shutil.rmtree(extract_dir, ignore_errors=True)
    shutil.rmtree(work_dir, ignore_errors=True)
    extract_zip(zip_path, extract_dir)
    out_theme_dir.mkdir(parents=True, exist_ok=True)

    cur_files = sorted(extract_dir.rglob("*.cur"))
    candidates: Dict[str, List[Path]] = {state: [] for state in OUTPUT_STATES}
    converted_all: List[Path] = []
    failed: List[str] = []

    for cur_file in cur_files:
        # Keep exported filename aligned with original cursor filename.
        out_png = unique_path(out_theme_dir / f"{cur_file.stem}.png")
        ok, err = convert_cur_to_png(magick_bin, cur_file, out_png, work_dir)
        if not ok:
            failed.append(f"{cur_file.name}: {err}")
            continue

        converted_all.append(out_png)
        source_key = detect_source_key(cur_file.stem)
        if source_key:
            for mapped_state in SOURCE_TO_STATES.get(source_key, []):
                candidates[mapped_state].append(out_png)

    resolved: Dict[str, str] = {}

    for state in OUTPUT_STATES:
        chosen = pick_candidate(candidates, converted_all, state)
        if chosen is None:
            continue

        resolved[state] = chosen.as_posix()

    return ThemeResult(
        theme_id=theme_id,
        label=label,
        states=resolved,
        source_zip=zip_path.as_posix(),
        failed_files=failed,
    )


def process_animated_zip(
    zip_path: Path,
    temp_dir: Path,
    out_animated_root: Path,
    magick_bin: str,
) -> ThemeResult:
    theme_id, label = theme_from_zip_name(zip_path.name)
    extract_dir = temp_dir / "extract_animated" / theme_id
    work_dir = temp_dir / "work_animated" / theme_id
    out_theme_dir = out_animated_root / theme_id

    shutil.rmtree(extract_dir, ignore_errors=True)
    shutil.rmtree(work_dir, ignore_errors=True)
    extract_zip(zip_path, extract_dir)
    out_theme_dir.mkdir(parents=True, exist_ok=True)

    ani_files = sorted(extract_dir.rglob("*.ani"))
    candidates: Dict[str, List[Path]] = {state: [] for state in OUTPUT_STATES}
    converted_all: List[Path] = []
    failed: List[str] = []

    for ani_file in ani_files:
        # Keep exported filename aligned with original cursor filename.
        out_webp = unique_path(out_theme_dir / f"{ani_file.stem}.webp")
        ok, err = convert_ani_to_webp(magick_bin, ani_file, out_webp, work_dir)
        if not ok:
            failed.append(f"{ani_file.name}: {err}")
            continue

        converted_all.append(out_webp)
        source_key = detect_source_key(ani_file.stem)
        if source_key:
            for mapped_state in SOURCE_TO_STATES.get(source_key, []):
                candidates[mapped_state].append(out_webp)

    resolved: Dict[str, str] = {}

    for state in OUTPUT_STATES:
        chosen = pick_candidate(candidates, converted_all, state)
        if chosen is None:
            continue

        resolved[state] = chosen.as_posix()

    return ThemeResult(
        theme_id=theme_id,
        label=label,
        states=resolved,
        source_zip=zip_path.as_posix(),
        failed_files=failed,
    )


def rel_path(path: str, root: Path) -> str:
    return Path(path).relative_to(root).as_posix()


def combine_manifest(
    root_dir: Path,
    static_results: List[ThemeResult],
    animated_results: List[ThemeResult],
) -> Dict:
    by_theme: Dict[str, Dict] = {}

    for result in static_results:
        entry = by_theme.setdefault(
            result.theme_id,
            {
                "id": result.theme_id,
                "label": result.label,
                "hotspots": HOTSPOTS,
                "static": {},
                "animated": {},
                "sources": {},
                "errors": {"static": [], "animated": []},
            },
        )
        entry["static"] = {
            state: rel_path(path, root_dir)
            for state, path in result.states.items()
        }
        entry["sources"]["static"] = rel_path(result.source_zip, root_dir)
        entry["errors"]["static"] = result.failed_files

    for result in animated_results:
        entry = by_theme.setdefault(
            result.theme_id,
            {
                "id": result.theme_id,
                "label": result.label,
                "hotspots": HOTSPOTS,
                "static": {},
                "animated": {},
                "sources": {},
                "errors": {"static": [], "animated": []},
            },
        )
        entry["animated"] = {
            state: rel_path(path, root_dir)
            for state, path in result.states.items()
        }
        entry["sources"]["animated"] = rel_path(result.source_zip, root_dir)
        entry["errors"]["animated"] = result.failed_files

    for theme in by_theme.values():
        for state in OUTPUT_STATES:
            if state not in theme["static"]:
                chosen = pick_candidate(
                    {key: [Path(value)] for key, value in theme["static"].items()},
                    [Path(value) for value in theme["static"].values()],
                    state,
                )
                if chosen is not None:
                    theme["static"][state] = chosen.as_posix()

            if state not in theme["animated"]:
                chosen = pick_candidate(
                    {key: [Path(value)] for key, value in theme["animated"].items()},
                    [Path(value) for value in theme["animated"].values()],
                    state,
                )
                if chosen is not None:
                    theme["animated"][state] = chosen.as_posix()

    theme_order = sorted(by_theme.keys())

    return {
        "requiredStates": LEGACY_STATES,
        "browserStates": OUTPUT_STATES,
        "themeOrder": theme_order,
        "themes": {theme_id: by_theme[theme_id] for theme_id in theme_order},
    }


def collect_zip_files(folder: Path, limit: int) -> List[Path]:
    files = sorted(folder.glob("*.zip"))
    if limit > 0:
        return files[:limit]
    return files


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert Windows cursor zip packages into web-ready assets.",
    )
    parser.add_argument("--magick", default="magick", help="Path to ImageMagick executable.")
    parser.add_argument("--root", default=".", help="Project root path.")
    parser.add_argument("--static-source", default="static", help="Static zip folder.")
    parser.add_argument("--animated-source", default="animated", help="Animated zip folder.")
    parser.add_argument("--output", default="assets", help="Output folder root.")
    parser.add_argument("--temp", default="assets/.tmp", help="Temporary work folder.")
    parser.add_argument("--limit", type=int, default=0, help="Only process first N zips per category.")
    parser.add_argument("--clean", action="store_true", help="Remove output folders before conversion.")
    parser.add_argument("--keep-temp", action="store_true", help="Keep temporary extracted files.")
    parser.add_argument("--skip-static", action="store_true", help="Skip static conversion.")
    parser.add_argument("--skip-animated", action="store_true", help="Skip animated conversion.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    static_source = (root / args.static_source).resolve()
    animated_source = (root / args.animated_source).resolve()
    output_root = (root / args.output).resolve()
    out_static = output_root / "static"
    out_animated = output_root / "animated"
    manifest_path = output_root / "manifest.json"
    manifest_js_path = output_root / "manifest.js"
    temp_root = (root / args.temp).resolve()

    if args.clean:
        shutil.rmtree(out_static, ignore_errors=True)
        shutil.rmtree(out_animated, ignore_errors=True)
        shutil.rmtree(temp_root, ignore_errors=True)

    output_root.mkdir(parents=True, exist_ok=True)
    temp_root.mkdir(parents=True, exist_ok=True)

    magick_bin = args.magick
    check = run_magick(magick_bin, ["-version"])
    if check.returncode != 0:
        print("ERROR: ImageMagick is not available. Please check --magick path.")
        return 1

    static_results: List[ThemeResult] = []
    animated_results: List[ThemeResult] = []

    if not args.skip_static:
        if not static_source.exists():
            print(f"WARNING: static source folder not found: {static_source}")
        else:
            static_zips = collect_zip_files(static_source, args.limit)
            print(f"[static] processing {len(static_zips)} zip(s)")
            for zip_file in static_zips:
                result = process_static_zip(zip_file, temp_root, out_static, magick_bin)
                static_results.append(result)
                print(
                    f"[static] {zip_file.name} -> theme={result.theme_id}, states={len(result.states)}, failed={len(result.failed_files)}"
                )

    if not args.skip_animated:
        if not animated_source.exists():
            print(f"WARNING: animated source folder not found: {animated_source}")
        else:
            animated_zips = collect_zip_files(animated_source, args.limit)
            print(f"[animated] processing {len(animated_zips)} zip(s)")
            for zip_file in animated_zips:
                result = process_animated_zip(zip_file, temp_root, out_animated, magick_bin)
                animated_results.append(result)
                print(
                    f"[animated] {zip_file.name} -> theme={result.theme_id}, states={len(result.states)}, failed={len(result.failed_files)}"
                )

    manifest = combine_manifest(root, static_results, animated_results)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest_js_path.write_text(
        "window.CURSOR_MANIFEST = " + json.dumps(manifest, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )

    if not args.keep_temp:
        shutil.rmtree(temp_root, ignore_errors=True)

    total_static_errors = sum(len(item.failed_files) for item in static_results)
    total_animated_errors = sum(len(item.failed_files) for item in animated_results)

    print("\nDone.")
    print(f"Manifest: {manifest_path}")
    print(f"Manifest JS: {manifest_js_path}")
    print(f"Themes: {len(manifest.get('themeOrder', []))}")
    print(f"Static conversion errors: {total_static_errors}")
    print(f"Animated conversion errors: {total_animated_errors}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
