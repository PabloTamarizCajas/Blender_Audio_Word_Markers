bl_info = {
    "name": "Audio Word Markers",
    "author": "Pablo Tamariz",
    "version": (1, 3, 0),
    "blender": (4, 2, 0),
    "location": "Timeline > Sidebar (N) > Audio Markers | 3D Viewport > Sidebar (N) > Audio Markers",
    "description": "Synchronizes voiceover audio with the Blender scene and automatically places word-by-word markers in the Timeline using local Whisper.cpp transcription.",
    "warning": "",
    "doc_url": "https://github.com/PabloTamarizCajas/Blender_Audio_Word_Markers",
    "tracker_url": "https://github.com/PabloTamarizCajas/Blender_Audio_Word_Markers/issues",
    "category": "Animation",
}

import bpy
from bpy.props import (
    StringProperty,
    IntProperty,
    FloatProperty,
    BoolProperty,
    EnumProperty,
    PointerProperty,
)
from bpy.types import Operator, Panel, PropertyGroup
import json
import os
import re
import shutil
import subprocess


# ------------------------------------------------------------------------
# Whisper Engine Locator
# ------------------------------------------------------------------------
def _find_ggml_model(directory):
    """Returns ggml-base.en.bin if present, otherwise the first ggml-*.bin model in directory."""
    if not directory or not os.path.isdir(directory):
        return None
    preferred = os.path.join(directory, "ggml-base.en.bin")
    if os.path.isfile(preferred):
        return preferred
    for fname in sorted(os.listdir(directory)):
        if fname.startswith("ggml-") and fname.endswith(".bin"):
            return os.path.join(directory, fname)
    return None


def get_whisper_engine():
    """Returns absolute paths to the whisper-cli executable and a GGML model file."""
    addon_dir = os.path.dirname(os.path.abspath(__file__))
    whisper_dir = os.path.join(addon_dir, "whisper")

    # 1. Environment variable overrides (optional)
    env_cli = os.environ.get("WHISPER_CLI_PATH", "").strip()
    env_model = os.environ.get("WHISPER_MODEL_PATH", "").strip()
    if env_cli and os.path.isfile(env_cli) and env_model and os.path.isfile(env_model):
        return env_cli, env_model

    # 2. Primary: Bundled inside the add-on's whisper/ folder
    cli_names = ("whisper-cli.exe", "whisper-cli")
    found_cli = None
    for name in cli_names:
        cand = os.path.join(whisper_dir, name)
        if os.path.isfile(cand):
            found_cli = cand
            break

    # 3. Secondary: Add-on root or system PATH
    if not found_cli:
        for name in cli_names:
            cand = os.path.join(addon_dir, name)
            if os.path.isfile(cand):
                found_cli = cand
                break
    if not found_cli:
        found_cli = shutil.which("whisper-cli") or shutil.which("whisper-cli.exe")

    # 4. Locate GGML model (env override, add-on whisper/ folder, or next to whisper-cli)
    found_model = env_model if (env_model and os.path.isfile(env_model)) else None
    if not found_model:
        found_model = _find_ggml_model(whisper_dir)
    if not found_model and found_cli:
        found_model = _find_ggml_model(os.path.dirname(found_cli))

    return found_cli, found_model


# ------------------------------------------------------------------------
# Transcription & Parsing
# ------------------------------------------------------------------------
def transcribe_audio_file(audio_path, cli_path, model_path):
    """Runs whisper-cli and returns clean word-level timestamp objects."""
    if not os.path.isfile(audio_path) or not os.path.isfile(cli_path) or not os.path.isfile(model_path):
        return []

    audio_dir = os.path.dirname(os.path.abspath(audio_path))
    base_name = os.path.splitext(os.path.basename(audio_path))[0]
    temp_prefix = os.path.join(audio_dir, f"{base_name}_temp_whisper")
    raw_json = temp_prefix + ".json"
    final_json = os.path.join(audio_dir, f"{base_name}_words.json")

    cmd = [
        cli_path,
        "-m", model_path,
        "-f", audio_path,
        "-ojf",
        "-of", temp_prefix,
        "-ml", "1",
        "-np",
    ]

    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    if not os.path.isfile(raw_json):
        return []

    with open(raw_json, "r", encoding="utf-8") as f:
        raw_data = json.load(f)

    punct = {".", ",", "!", "?", ":", ";", "--", "-"}
    clean_words = []
    for item in raw_data.get("transcription", []):
        t = item.get("text", "").strip()
        if not t:
            continue
        ms_from = item.get("offsets", {}).get("from", 0)
        ms_to = item.get("offsets", {}).get("to", 0)
        start_sec = round(ms_from / 1000.0, 3)
        end_sec = round(ms_to / 1000.0, 3)
        if t in punct and clean_words:
            clean_words[-1]["word"] += t
        else:
            clean_words.append({"word": t, "start": start_sec, "end": end_sec})

    with open(final_json, "w", encoding="utf-8") as f:
        json.dump({
            "audio_file": os.path.basename(audio_path),
            "total_words": len(clean_words),
            "words": clean_words,
        }, f, indent=2, ensure_ascii=False)

    if os.path.isfile(raw_json):
        os.remove(raw_json)

    return clean_words


def load_words_from_file(filepath):
    """Loads word objects from existing JSON or SRT file."""
    if not filepath or not os.path.isfile(filepath):
        return []

    ext = os.path.splitext(filepath)[1].lower()
    words = []

    if ext == ".json":
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)

            if isinstance(data, dict) and "words" in data:
                return data["words"]

            if isinstance(data, dict) and "transcription" in data:
                punct = {".", ",", "!", "?", ":", ";", "--", "-"}
                for item in data.get("transcription", []):
                    t = item.get("text", "").strip()
                    if not t:
                        continue
                    ms_from = item.get("offsets", {}).get("from", 0)
                    ms_to = item.get("offsets", {}).get("to", 0)
                    start_sec = round(ms_from / 1000.0, 3)
                    end_sec = round(ms_to / 1000.0, 3)
                    if t in punct and words:
                        words[-1]["word"] += t
                    else:
                        words.append({"word": t, "start": start_sec, "end": end_sec})
                return words

            if isinstance(data, list):
                return data
        except Exception as e:
            print(f"[Audio Word Markers] Error reading JSON: {e}")
            return []

    elif ext == ".srt":
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            pattern = re.compile(
                r"(\d+)\s+(\d{2}:\d{2}:\d{2}[,\.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,\.]\d{3})\s+([\s\S]*?)(?=\n{2,}|\Z)"
            )
            for match in pattern.finditer(content):
                start_str = match.group(2).replace(",", ".")
                end_str = match.group(3).replace(",", ".")
                text_block = match.group(4).strip()

                def parse_time(ts):
                    parts = ts.split(":")
                    return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])

                start_sec = parse_time(start_str)
                end_sec = parse_time(end_str)
                tokens = text_block.split()
                if not tokens:
                    continue
                step = (end_sec - start_sec) / len(tokens)
                for i, token in enumerate(tokens):
                    w_start = round(start_sec + i * step, 3)
                    w_end = round(w_start + step, 3)
                    words.append({"word": token, "start": w_start, "end": w_end})
        except Exception as e:
            print(f"[Audio Word Markers] Error reading SRT: {e}")
            return []

    return words


# ------------------------------------------------------------------------
# Settings & Properties
# ------------------------------------------------------------------------
def on_audio_path_changed(self, context):
    """Automatically resets or updates transcript when audio changes."""
    if not self.audio_path or not os.path.isfile(self.audio_path):
        self.transcript_path = ""
        return
    expected_json = os.path.splitext(self.audio_path)[0] + "_words.json"
    if os.path.isfile(expected_json):
        self.transcript_path = expected_json
    else:
        self.transcript_path = ""


class AWM_Settings(PropertyGroup):
    audio_path: StringProperty(
        name="Audio File",
        subtype='FILE_PATH',
        update=on_audio_path_changed,
        description="Path to voiceover audio file (.mp3, .wav)",
    )
    transcript_path: StringProperty(
        name="Transcript File",
        subtype='FILE_PATH',
        description="Path to words JSON transcript. Detected or generated automatically",
    )
    frame_start: IntProperty(
        name="Start Frame",
        default=30,
        min=-1000,
        max=100000,
        description="Frame where speech or selected range begins (e.g. 30 for 1 sec padding)",
    )
    sync_scene_start: BoolProperty(
        name="Set Scene Start Frame",
        default=True,
        description="Sets scene.frame_start to match Start Frame",
    )
    sync_vse_audio: BoolProperty(
        name="Add Audio to Sequencer (VSE)",
        default=True,
        description="Inserts audio into Video Sequencer synchronized for real-time playback with Spacebar",
    )
    range_mode: EnumProperty(
        name="Range Mode",
        items=[
            ('ALL', "All Audio", "Generate markers for entire voiceover"),
            ('TIME', "By Seconds", "Filter by start and end seconds (e.g. 0.0s to 5.5s)"),
            ('WORD', "By Words", "Filter by word count (e.g. word #1 to #20)"),
        ],
        default='ALL',
        description="Portion of voiceover to import into this scene",
    )
    time_start: FloatProperty(
        name="Start (s)",
        default=0.0,
        min=0.0,
        precision=2,
        unit='TIME',
        description="Start time in seconds",
    )
    time_end: FloatProperty(
        name="End (s)",
        default=10.0,
        min=0.0,
        precision=2,
        unit='TIME',
        description="End time in seconds",
    )
    word_start_idx: IntProperty(
        name="Word From (#)",
        default=1,
        min=1,
        description="First word index (1-based)",
    )
    word_end_idx: IntProperty(
        name="Word To (#)",
        default=25,
        min=1,
        description="Last word index",
    )
    alignment_mode: EnumProperty(
        name="Alignment",
        items=[
            ('ABSOLUTE', "Global (Master Timeline)", "Start Frame corresponds to 0.0s of master audio"),
            ('RELATIVE', "Align to Shot (Relative)", "First word of selection begins exactly at Start Frame"),
        ],
        default='ABSOLUTE',
        description="How to align markers when animating a specific shot/clip",
    )
    clear_existing_markers: BoolProperty(
        name="Clear Previous Markers",
        default=True,
        description="Remove existing timeline markers before adding new ones",
    )


# ------------------------------------------------------------------------
# Operator: Auto-Detect Project Audio
# ------------------------------------------------------------------------
class AWM_OT_AutoDetectAudio(Operator):
    bl_idname = "audio_markers.auto_detect"
    bl_label = "Auto-detect in Project"
    bl_description = "Searches for audio files in project directories relative to this .blend file"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        settings = context.scene.audio_word_markers
        blend_path = bpy.data.filepath

        search_dirs = []
        if blend_path:
            b_dir = os.path.dirname(os.path.abspath(blend_path))
            search_dirs.extend([
                b_dir,
                os.path.join(b_dir, "Project_Info"),
                os.path.join(b_dir, "..", "Project_Info"),
                os.path.join(b_dir, ".."),
                os.path.join(b_dir, "..", "..", "Project_Info"),
                os.path.join(b_dir, "..", ".."),
            ])

        found_audio = None
        found_json = None

        for d in search_dirs:
            norm_d = os.path.abspath(d)
            if not os.path.isdir(norm_d):
                continue
            try:
                files = os.listdir(norm_d)
            except Exception:
                continue

            for f in files:
                f_lower = f.lower()
                full_f = os.path.join(norm_d, f)
                if not found_audio and (f_lower.endswith(".mp3") or f_lower.endswith(".wav")):
                    found_audio = full_f
                if not found_json and f_lower.endswith("_words.json"):
                    found_json = full_f

            if found_audio and found_json:
                break

        if found_audio:
            settings.audio_path = found_audio
            if not found_json:
                base_no_ext = os.path.splitext(found_audio)[0]
                cand = base_no_ext + "_words.json"
                if os.path.isfile(cand):
                    found_json = cand
            if found_json:
                settings.transcript_path = found_json
                self.report({'INFO'}, f"Detected: {os.path.basename(found_audio)} (JSON found)")
            else:
                settings.transcript_path = ""
                self.report({'INFO'}, f"Detected: {os.path.basename(found_audio)} (ready to sync)")
            return {'FINISHED'}

        self.report({'WARNING'}, "No .mp3 or .wav file found near this .blend file")
        return {'CANCELLED'}


# ------------------------------------------------------------------------
# Operator: Sync Audio & Generate Markers (1 Click)
# ------------------------------------------------------------------------
class AWM_OT_GenerateAndSync(Operator):
    bl_idname = "audio_markers.generate_and_sync"
    bl_label = "Sync Audio & Generate Markers"
    bl_description = "Transcribes audio (if needed), loads audio strip into Sequencer and places markers in Timeline"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        settings = scene.audio_word_markers
        fps = scene.render.fps / (scene.render.fps_base or 1.0)

        # 1. Validate audio file
        audio_path = settings.audio_path
        if not audio_path or not os.path.isfile(audio_path):
            self.report({'ERROR'}, "Please select a valid audio file (.mp3 or .wav) first")
            return {'CANCELLED'}

        # 2. Load or transcribe words
        words = []
        expected_json = os.path.splitext(audio_path)[0] + "_words.json"

        # Check if current transcript_path matches this audio
        if settings.transcript_path and os.path.isfile(settings.transcript_path):
            base_audio = os.path.splitext(os.path.basename(audio_path))[0]
            if base_audio.lower() in os.path.basename(settings.transcript_path).lower():
                words = load_words_from_file(settings.transcript_path)
            else:
                settings.transcript_path = ""

        # Check if words JSON already exists on disk
        if not words and os.path.isfile(expected_json):
            words = load_words_from_file(expected_json)
            settings.transcript_path = expected_json

        # Transcribe with Whisper if no words exist yet
        if not words:
            cli_path, model_path = get_whisper_engine()
            if not cli_path or not model_path:
                self.report({'ERROR'}, "Whisper engine files missing. Place whisper-cli and a ggml-*.bin model in the add-on's 'whisper/' folder (see README).")
                return {'CANCELLED'}

            self.report({'INFO'}, "Transcribing audio with Whisper AI, please wait a few seconds...")
            try:
                words = transcribe_audio_file(audio_path, cli_path, model_path)
                if os.path.isfile(expected_json):
                    settings.transcript_path = expected_json
            except Exception as e:
                self.report({'ERROR'}, f"Transcription failed: {e}")
                return {'CANCELLED'}

        if not words:
            self.report({'ERROR'}, "Could not extract words from audio")
            return {'CANCELLED'}

        # 3. Filter by range
        selected = []
        if settings.range_mode == 'ALL':
            selected = list(words)
        elif settings.range_mode == 'TIME':
            s_t = settings.time_start
            e_t = settings.time_end
            for w in words:
                if w.get("start", 0.0) >= s_t and w.get("start", 0.0) <= e_t:
                    selected.append(w)
        elif settings.range_mode == 'WORD':
            w_s = max(1, settings.word_start_idx) - 1
            w_e = max(w_s + 1, settings.word_end_idx)
            selected = words[w_s:w_e]

        if not selected:
            self.report({'WARNING'}, "The selected range contains no words")
            return {'CANCELLED'}

        # 4. Clear existing markers
        if settings.clear_existing_markers:
            scene.timeline_markers.clear()

        # 5. Place Timeline Markers
        first_word_time = selected[0].get("start", 0.0)
        base_frame_start = settings.frame_start
        created_count = 0
        last_frame = base_frame_start

        for w in selected:
            w_text = str(w.get("word", "")).strip()
            if not w_text:
                continue
            w_start = w.get("start", 0.0)

            if settings.alignment_mode == 'ABSOLUTE':
                frame = base_frame_start + round(w_start * fps)
            else:  # RELATIVE
                frame = base_frame_start + round((w_start - first_word_time) * fps)

            scene.timeline_markers.new(name=w_text, frame=frame)
            created_count += 1
            last_frame = max(last_frame, frame)

        # 6. Set Scene Start Frame
        if settings.sync_scene_start:
            scene.frame_start = base_frame_start

        # 7. Add / Sync audio in Sequencer (VSE)
        if settings.sync_vse_audio and os.path.isfile(audio_path):
            seq = scene.sequence_editor
            if not seq:
                seq = scene.sequence_editor_create()

            for s in list(seq.sequences):
                if s.name.startswith("Voiceover") or s.name.startswith("Audio_Track"):
                    seq.sequences.remove(s)

            channel = 1
            used_channels = {s.channel for s in seq.sequences}
            while channel in used_channels:
                channel += 1

            if settings.alignment_mode == 'ABSOLUTE':
                seq.sequences.new_sound(
                    name="Voiceover",
                    filepath=audio_path,
                    channel=channel,
                    frame_start=base_frame_start,
                )
            else:
                snd = seq.sequences.new_sound(
                    name="Voiceover",
                    filepath=audio_path,
                    channel=channel,
                    frame_start=base_frame_start,
                )
                snd.frame_offset_start = round(first_word_time * fps)

            scene.sync_mode = 'AUDIO_SYNC'

        self.report({'INFO'}, f"Success! Audio synced & {created_count} markers created (Frames {base_frame_start} to {last_frame})")
        return {'FINISHED'}


# ------------------------------------------------------------------------
# Operator: Clear Timeline Markers
# ------------------------------------------------------------------------
class AWM_OT_ClearMarkers(Operator):
    bl_idname = "audio_markers.clear_markers"
    bl_label = "Clear Markers"
    bl_description = "Clears all markers from this scene's timeline"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        context.scene.timeline_markers.clear()
        self.report({'INFO'}, "Timeline markers cleared")
        return {'FINISHED'}


# ------------------------------------------------------------------------
# Sidebar Panel (N-Panel in Timeline and 3D Viewport)
# ------------------------------------------------------------------------
class AWM_PT_BasePanel:
    bl_label = "Audio Word Markers"
    bl_category = "Audio Markers"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        settings = scene.audio_word_markers

        # 1. AUDIO FILE
        box_files = layout.box()
        box_files.label(text="Voiceover Audio:", icon='SOUND')
        row_auto = box_files.row(align=True)
        row_auto.operator("audio_markers.auto_detect", text="Auto-detect in Project", icon='VIEWZOOM')

        box_files.prop(settings, "audio_path", text="")

        # 2. TIMING & SYNC
        box_sync = layout.box()
        box_sync.label(text="Timing & Sync:", icon='TIME')
        col_start = box_sync.column(align=True)
        col_start.prop(settings, "frame_start", text="Start Frame")
        box_sync.prop(settings, "sync_scene_start")
        box_sync.prop(settings, "sync_vse_audio")

        # 3. RANGE / SHOT CONTROL
        box_range = layout.box()
        box_range.label(text="Range / Shot Control:", icon='PREVIEW_RANGE')
        box_range.prop(settings, "range_mode", text="Mode")

        if settings.range_mode == 'TIME':
            row = box_range.row(align=True)
            row.prop(settings, "time_start", text="Start (s)")
            row.prop(settings, "time_end", text="End (s)")
        elif settings.range_mode == 'WORD':
            row = box_range.row(align=True)
            row.prop(settings, "word_start_idx", text="Word From")
            row.prop(settings, "word_end_idx", text="Word To")

        if settings.range_mode != 'ALL':
            box_range.prop(settings, "alignment_mode")

        box_range.prop(settings, "clear_existing_markers")

        # 4. ACTION BUTTONS
        layout.separator()
        col_act = layout.column(align=True)
        col_act.scale_y = 1.6
        col_act.operator("audio_markers.generate_and_sync", text="Sync Audio & Generate Markers", icon='PLAY')

        col_clear = layout.column(align=True)
        col_clear.scale_y = 1.0
        col_clear.operator("audio_markers.clear_markers", text="Clear Markers", icon='X')


class AWM_PT_TimelinePanel(Panel, AWM_PT_BasePanel):
    bl_space_type = 'DOPESHEET_EDITOR'
    bl_region_type = 'UI'


class AWM_PT_View3DPanel(Panel, AWM_PT_BasePanel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'


# ------------------------------------------------------------------------
# Registration
# ------------------------------------------------------------------------
classes = (
    AWM_Settings,
    AWM_OT_AutoDetectAudio,
    AWM_OT_GenerateAndSync,
    AWM_OT_ClearMarkers,
    AWM_PT_TimelinePanel,
    AWM_PT_View3DPanel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.audio_word_markers = PointerProperty(type=AWM_Settings)


def unregister():
    if hasattr(bpy.types.Scene, "audio_word_markers"):
        del bpy.types.Scene.audio_word_markers
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
