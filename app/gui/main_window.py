from pathlib import Path
import threading
import customtkinter as ctk
from tkinter import filedialog, messagebox

from app.config.language_config import (
    get_language_code,
    get_language_display_code,
    get_language_names,
)
from app.config.model_config import (
    get_model_names,
    get_model_info,
    get_model_disabled_reason,
    get_model_recommendation_info,
    get_recommended_model_for_language,
    get_supported_models_for_language,
    is_model_implemented,
)
from app.core.audio_utils import get_media_duration
from app.core.cache_utils import (
    cleanup_temp_cache,
    get_huggingface_cache_dir,
    get_whisper_cache_dir,
)
from app.core.model_manager import ModelManager
from app.core.transcriber import Transcriber


DEVICE_OPTIONS = {
    "Auto": "auto",
    "CPU": "cpu",
    "GPU / CUDA": "cuda",
}

MAX_LOG_LINES = 1200
LOG_TRIM_LINES = 250
LONG_MEDIA_WARNING_SECONDS = 30 * 60


class MainWindow(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("AI Voice Transcriptor")
        self.geometry("1280x820")
        self.minsize(1050, 720)
        self.resizable(True, True)

        self.is_transcribing = False
        self.is_auto_updating_model = False
        self.is_progress_indeterminate = False
        self.log_line_count = 0

        self.input_file_var = ctk.StringVar()
        self.output_file_var = ctk.StringVar(value="outputs/output.srt")
        self.device_var = ctk.StringVar(value="Auto")

        default_language = "Taiwan Mandarin / Traditional Chinese (zh-TW)"
        if default_language not in get_language_names():
            default_language = get_language_names()[0]

        self.language_var = ctk.StringVar(value=default_language)

        default_language_code = get_language_display_code(default_language)
        initial_model_options = self._get_model_options_for_language(default_language_code)
        default_model = get_recommended_model_for_language(default_language_code)

        if default_model not in initial_model_options:
            default_model = initial_model_options[0]

        self.model_var = ctk.StringVar(value=default_model)

        self._build_ui()
        self._refresh_model_options_for_current_language(log_change=False)
        self.update_progress(0.0, "Ready", "-")

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=3, minsize=330)
        self.grid_columnconfigure(1, weight=7, minsize=650)
        self.grid_rowconfigure(0, weight=1)

        control_wrapper = ctk.CTkFrame(self)
        control_wrapper.grid(row=0, column=0, sticky="nsew", padx=(18, 9), pady=18)
        control_wrapper.grid_columnconfigure(0, weight=1)
        control_wrapper.grid_rowconfigure(0, weight=1)

        control_panel = ctk.CTkScrollableFrame(control_wrapper)
        control_panel.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        control_panel.grid_columnconfigure(0, weight=1)

        title_label = ctk.CTkLabel(
            control_panel,
            text="AI Voice\nTranscriptor",
            font=("Arial", 28, "bold"),
            justify="left",
        )
        title_label.grid(row=0, column=0, sticky="w", padx=22, pady=(24, 4))

        subtitle_label = ctk.CTkLabel(
            control_panel,
            text="Taiwan Traditional Chinese\nSubtitle Generator",
            font=("Arial", 14),
            justify="left",
        )
        subtitle_label.grid(row=1, column=0, sticky="w", padx=22, pady=(0, 20))

        input_label = ctk.CTkLabel(
            control_panel,
            text="Input File",
            font=("Arial", 13, "bold"),
        )
        input_label.grid(row=2, column=0, sticky="w", padx=22, pady=(0, 6))

        input_entry = ctk.CTkEntry(
            control_panel,
            textvariable=self.input_file_var,
            placeholder_text="Select audio or video file",
        )
        input_entry.grid(row=3, column=0, sticky="ew", padx=22, pady=(0, 8))

        browse_input_btn = ctk.CTkButton(
            control_panel,
            text="Browse Input File",
            height=34,
            command=self.browse_input_file,
        )
        browse_input_btn.grid(row=4, column=0, sticky="ew", padx=22, pady=(0, 14))

        language_label = ctk.CTkLabel(
            control_panel,
            text="Language",
            font=("Arial", 13, "bold"),
        )
        language_label.grid(row=5, column=0, sticky="w", padx=22, pady=(0, 6))

        language_menu = ctk.CTkOptionMenu(
            control_panel,
            variable=self.language_var,
            values=get_language_names(),
            command=self.on_language_changed,
        )
        language_menu.grid(row=6, column=0, sticky="ew", padx=22, pady=(0, 14))

        model_label = ctk.CTkLabel(
            control_panel,
            text="ASR Model",
            font=("Arial", 13, "bold"),
        )
        model_label.grid(row=7, column=0, sticky="w", padx=22, pady=(0, 6))

        initial_language_code = get_language_display_code(self.language_var.get())
        initial_model_options = self._get_model_options_for_language(initial_language_code)

        self.model_menu = ctk.CTkOptionMenu(
            control_panel,
            variable=self.model_var,
            values=initial_model_options,
            command=self.on_model_changed,
        )
        self.model_menu.grid(row=8, column=0, sticky="ew", padx=22, pady=(0, 6))

        self.model_hint_label = ctk.CTkLabel(
            control_panel,
            text="",
            font=("Arial", 11),
            justify="left",
            text_color="gray",
            wraplength=280,
        )
        self.model_hint_label.grid(row=9, column=0, sticky="w", padx=22, pady=(0, 14))

        device_label = ctk.CTkLabel(
            control_panel,
            text="Device",
            font=("Arial", 13, "bold"),
        )
        device_label.grid(row=10, column=0, sticky="w", padx=22, pady=(0, 6))

        device_menu = ctk.CTkOptionMenu(
            control_panel,
            variable=self.device_var,
            values=list(DEVICE_OPTIONS.keys()),
        )
        device_menu.grid(row=11, column=0, sticky="ew", padx=22, pady=(0, 14))

        output_file_label = ctk.CTkLabel(
            control_panel,
            text="Output File",
            font=("Arial", 13, "bold"),
        )
        output_file_label.grid(row=12, column=0, sticky="w", padx=22, pady=(0, 6))

        output_file_entry = ctk.CTkEntry(
            control_panel,
            textvariable=self.output_file_var,
            placeholder_text="example: outputs/my_subtitle.srt",
        )
        output_file_entry.grid(row=13, column=0, sticky="ew", padx=22, pady=(0, 8))

        browse_output_file_btn = ctk.CTkButton(
            control_panel,
            text="Browse Output File",
            height=34,
            command=self.browse_output_file,
        )
        browse_output_file_btn.grid(row=14, column=0, sticky="ew", padx=22, pady=(0, 18))

        self.start_btn = ctk.CTkButton(
            control_panel,
            text="Start Transcription",
            height=44,
            font=("Arial", 14, "bold"),
            command=self.start_transcription,
        )
        self.start_btn.grid(row=15, column=0, sticky="ew", padx=22, pady=(0, 12))

        clear_log_btn = ctk.CTkButton(
            control_panel,
            text="Clear Log",
            height=34,
            fg_color="gray",
            hover_color="#666666",
            command=self.clear_log,
        )
        clear_log_btn.grid(row=16, column=0, sticky="ew", padx=22, pady=(0, 10))

        clear_temp_btn = ctk.CTkButton(
            control_panel,
            text="Clear Temp Cache",
            height=34,
            fg_color="#555555",
            hover_color="#666666",
            command=self.clear_temp_cache,
        )
        clear_temp_btn.grid(row=17, column=0, sticky="ew", padx=22, pady=(0, 10))

        clear_model_btn = ctk.CTkButton(
            control_panel,
            text="Clear Model Cache",
            height=34,
            fg_color="#8a4b4b",
            hover_color="#9c5a5a",
            command=self.clear_model_cache,
        )
        clear_model_btn.grid(row=18, column=0, sticky="ew", padx=22, pady=(0, 18))

        hint_label = ctk.CTkLabel(
            control_panel,
            text=(
                "Model list changes automatically\n"
                "based on selected language.\n\n"
                "v1 supported models:\n"
                "- Official Whisper Large v3\n"
                "- Official Whisper Turbo\n\n"
                "BELLE-2 models are planned but\n"
                "temporarily unsupported in v1.\n\n"
                "GPU requires CUDA-enabled PyTorch."
            ),
            font=("Arial", 12),
            justify="left",
            text_color="gray",
            wraplength=280,
        )
        hint_label.grid(row=19, column=0, sticky="w", padx=22, pady=(0, 24))

        log_panel = ctk.CTkFrame(self)
        log_panel.grid(row=0, column=1, sticky="nsew", padx=(9, 18), pady=18)

        log_panel.grid_columnconfigure(0, weight=1)
        log_panel.grid_rowconfigure(3, weight=1)

        log_header_frame = ctk.CTkFrame(log_panel, fg_color="transparent")
        log_header_frame.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 8))
        log_header_frame.grid_columnconfigure(0, weight=1)

        log_title = ctk.CTkLabel(
            log_header_frame,
            text="Transcription Log",
            font=("Arial", 22, "bold"),
        )
        log_title.grid(row=0, column=0, sticky="w")

        self.status_label = ctk.CTkLabel(
            log_header_frame,
            text="Status: Ready",
            font=("Arial", 13),
            text_color="gray",
        )
        self.status_label.grid(row=1, column=0, sticky="w", pady=(4, 0))

        progress_frame = ctk.CTkFrame(log_panel)
        progress_frame.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 10))
        progress_frame.grid_columnconfigure(0, weight=1)

        self.progress_bar = ctk.CTkProgressBar(progress_frame)
        self.progress_bar.grid(row=0, column=0, sticky="ew", padx=14, pady=(14, 6))
        self.progress_bar.set(0)

        self.progress_percent_label = ctk.CTkLabel(
            progress_frame,
            text="Progress: 0%",
            font=("Arial", 13, "bold"),
        )
        self.progress_percent_label.grid(row=1, column=0, sticky="w", padx=14, pady=(0, 2))

        self.current_task_label = ctk.CTkLabel(
            progress_frame,
            text="Current Task: Ready",
            font=("Arial", 12),
            text_color="gray",
            wraplength=760,
            justify="left",
        )
        self.current_task_label.grid(row=2, column=0, sticky="w", padx=14, pady=(0, 2))

        self.current_chunk_label = ctk.CTkLabel(
            progress_frame,
            text="Current Chunk: -",
            font=("Arial", 12),
            text_color="gray",
            wraplength=760,
            justify="left",
        )
        self.current_chunk_label.grid(row=3, column=0, sticky="w", padx=14, pady=(0, 14))

        log_box_label = ctk.CTkLabel(
            log_panel,
            text="Detailed Log",
            font=("Arial", 14, "bold"),
        )
        log_box_label.grid(row=2, column=0, sticky="w", padx=18, pady=(0, 6))

        self.log_box = ctk.CTkTextbox(
            log_panel,
            wrap="word",
            font=("Consolas", 13),
        )
        self.log_box.grid(row=3, column=0, sticky="nsew", padx=18, pady=(0, 18))

        self.log("Ready.")

    def _get_model_options_for_language(self, language_display_code: str) -> list:
        """
        Return selectable models for the selected language.

        v1 behavior:
            - Show both supported and planned models.
            - Unsupported planned models are blocked when Start is clicked.
        """
        supported_models = get_supported_models_for_language(language_display_code)

        if supported_models:
            return supported_models

        return get_model_names()

    def _refresh_model_options_for_current_language(self, log_change: bool = True):
        language_name = self.language_var.get().strip()
        language_display_code = get_language_display_code(language_name)

        model_options = self._get_model_options_for_language(language_display_code)
        recommended_model = get_recommended_model_for_language(language_display_code)

        if recommended_model not in model_options:
            recommended_model = model_options[0]

        self.model_menu.configure(values=model_options)

        self.is_auto_updating_model = True
        self.model_var.set(recommended_model)
        self.is_auto_updating_model = False

        self._update_model_hint()

        if log_change:
            recommendation_info = get_model_recommendation_info(language_display_code)
            supported_models = get_supported_models_for_language(language_display_code)

            self.log("=" * 80)
            self.log(f"Language changed: {language_name}")
            self.log("Model dropdown has been updated for the selected language.")
            self.log(f"Selected recommended model: {recommended_model}")
            self.log(f"Reason: {recommendation_info['reason']}")

            if supported_models:
                self.log("Compatible model options:")
                for model_name in supported_models:
                    implemented_text = (
                        "supported in v1"
                        if is_model_implemented(model_name)
                        else "planned / temporarily unsupported"
                    )
                    self.log(f"- {model_name} ({implemented_text})")

            self.log("=" * 80)

    def on_language_changed(self, selected_language: str):
        self._refresh_model_options_for_current_language(log_change=True)

    def on_model_changed(self, selected_model: str):
        if self.is_auto_updating_model:
            return

        self._update_model_hint()

        language_name = self.language_var.get().strip()
        language_display_code = get_language_display_code(language_name)
        recommended_model = get_recommended_model_for_language(language_display_code)

        if selected_model != recommended_model:
            self.log(
                f"Manual model override: selected '{selected_model}', "
                f"recommended for {language_display_code} is '{recommended_model}'."
            )

    def _update_model_hint(self):
        language_name = self.language_var.get().strip()
        language_display_code = get_language_display_code(language_name)
        recommended_model = get_recommended_model_for_language(language_display_code)
        current_model = self.model_var.get().strip()

        model_options = self._get_model_options_for_language(language_display_code)
        model_info = get_model_info(current_model)

        implemented_text = (
            "Supported in v1"
            if is_model_implemented(current_model)
            else "Planned / temporarily unsupported"
        )

        hint = (
            f"Selectable for {language_display_code}: {len(model_options)} model(s)\n"
            f"Recommended: {recommended_model}\n"
            f"Current: {current_model} ({implemented_text})\n"
            f"Backend: {model_info.get('backend', 'unknown')}"
        )

        self.model_hint_label.configure(text=hint)

    def browse_input_file(self):
        file_path = filedialog.askopenfilename(
            title="Select audio or video file",
            filetypes=[
                ("Media files", "*.mp3 *.wav *.m4a *.flac *.aac *.ogg *.mp4 *.mov *.mkv *.webm"),
                ("Audio files", "*.mp3 *.wav *.m4a *.flac *.aac *.ogg"),
                ("Video files", "*.mp4 *.mov *.mkv *.webm"),
                ("All files", "*.*"),
            ],
        )

        if file_path:
            self.input_file_var.set(file_path)

            input_stem = Path(file_path).stem
            current_output = self.output_file_var.get().strip()

            if not current_output or current_output == "outputs/output.srt":
                self.output_file_var.set(str(Path("outputs") / f"{input_stem}.srt"))

            self.log(f"Selected input file: {file_path}")

    def browse_output_file(self):
        initial_file = self.output_file_var.get().strip()

        if initial_file:
            initial_path = Path(initial_file)
            initial_dir = initial_path.parent if str(initial_path.parent) != "." else Path("outputs")
            initial_name = initial_path.name
        else:
            initial_dir = Path("outputs")
            initial_name = "output.srt"

        file_path = filedialog.asksaveasfilename(
            title="Select output SRT file",
            defaultextension=".srt",
            initialdir=str(initial_dir),
            initialfile=initial_name,
            filetypes=[
                ("SRT subtitle file", "*.srt"),
                ("All files", "*.*"),
            ],
        )

        if file_path:
            output_path = Path(file_path)

            if output_path.suffix.lower() != ".srt":
                output_path = output_path.with_suffix(".srt")

            self.output_file_var.set(str(output_path))
            self.log(f"Selected output file: {output_path}")

    def start_transcription(self):
        input_file = self.input_file_var.get().strip()
        output_file = self.output_file_var.get().strip()
        model_name = self.model_var.get().strip()

        language_name = self.language_var.get().strip()
        language_code = get_language_code(language_name)
        language_display = get_language_display_code(language_name)

        device_label = self.device_var.get().strip()
        device_mode = DEVICE_OPTIONS.get(device_label, "auto")

        if not input_file:
            messagebox.showerror("Error", "Please select an input file.")
            return

        if not output_file:
            messagebox.showerror("Error", "Please select an output file.")
            return

        if not is_model_implemented(model_name):
            disabled_reason = get_model_disabled_reason(model_name)

            messagebox.showwarning(
                "Model Temporarily Unsupported",
                f"The selected model is temporarily unsupported in v1:\n\n"
                f"{model_name}\n\n"
                f"Reason:\n{disabled_reason}\n\n"
                "Please use one of the supported v1 models:\n\n"
                "- Official Whisper Large v3\n"
                "- Official Whisper Turbo",
            )
            return

        output_path = Path(output_file)

        if output_path.suffix.lower() != ".srt":
            output_path = output_path.with_suffix(".srt")
            self.output_file_var.set(str(output_path))

        if not self._confirm_output_overwrite(output_path):
            return

        if not self._confirm_long_media(input_file):
            return

        output_folder = str(output_path.parent)
        output_filename = output_path.name

        self.is_transcribing = True
        self.start_btn.configure(state="disabled")
        self.set_status("Running")
        self.update_progress(0.0, "Starting transcription...", "-")
        self.log("=" * 80)
        self.log("Starting transcription...")
        self.log(f"Input file: {input_file}")
        self.log(f"Output file: {output_path}")
        self.log(f"Model: {model_name}")
        self.log(f"Language: {language_name}")
        self.log(f"Language backend code: {language_code if language_code else 'auto'}")
        self.log(f"Device: {device_label}")

        thread = threading.Thread(
            target=self._run_transcription,
            args=(
                input_file,
                output_folder,
                output_filename,
                model_name,
                language_code,
                language_display,
                device_mode,
            ),
            daemon=True,
        )
        thread.start()

    def _confirm_output_overwrite(self, output_path: Path) -> bool:
        if not output_path.exists():
            return True

        return messagebox.askyesno(
            "Overwrite Existing File",
            "The output SRT file already exists:\n\n"
            f"{output_path}\n\n"
            "Do you want to overwrite it?",
        )

    def _confirm_long_media(self, input_file: str) -> bool:
        duration = get_media_duration(input_file)

        if duration is None:
            return True

        if duration < LONG_MEDIA_WARNING_SECONDS:
            return True

        minutes = duration / 60
        estimated_chunks = int((duration + 29) // 30)

        return messagebox.askyesno(
            "Long Media Warning",
            f"This media file is about {minutes:.1f} minutes long.\n\n"
            f"Estimated chunks: {estimated_chunks}\n\n"
            "Large models may take a long time, especially on CPU.\n"
            "Do you want to continue?",
        )

    def _thread_safe_log(self, message: str):
        self.after(0, lambda: self.log(message))

    def _thread_safe_progress(self, value: float, task: str, chunk_status: str):
        self.after(0, lambda: self.update_progress(value, task, chunk_status))

    def _run_transcription(
        self,
        input_file: str,
        output_folder: str,
        output_filename: str,
        model_name: str,
        language_code,
        language_display: str,
        device_mode: str,
    ):
        transcriber = Transcriber(
            model_name=model_name,
            language_code=language_code,
            language_display=language_display,
            device_mode=device_mode,
            log_callback=self._thread_safe_log,
            progress_callback=self._thread_safe_progress,
        )

        result = transcriber.transcribe_to_srt(
            input_file=input_file,
            output_folder=output_folder,
            output_filename=output_filename,
        )

        self.after(0, lambda: self._handle_transcription_result(result))

    def _handle_transcription_result(self, result):
        self.is_transcribing = False
        self.start_btn.configure(state="normal")
        self._stop_indeterminate_progress_if_needed()

        if result.success:
            self.set_status("Completed")
            self.update_progress(1.0, "Completed", "Done")
            self.log("Completed.")
            self.log(f"Output: {result.output_path}")
            self.log("=" * 80)
            messagebox.showinfo(
                "Completed",
                f"{result.message}\n\nSRT file:\n{result.output_path}",
            )
        else:
            self.set_status("Failed")
            self.update_progress(0.0, "Failed", "Error")
            self.log("Failed.")
            self.log(result.message)
            self.log("=" * 80)
            messagebox.showerror("Error", result.message)

    def update_progress(self, value: float, task: str, chunk_status: str):
        value = max(0.0, min(1.0, value))
        percent = int(round(value * 100))

        if self._is_model_loading_task(task):
            self._start_indeterminate_progress()
            self.progress_percent_label.configure(text="Progress: loading model...")
        else:
            self._stop_indeterminate_progress_if_needed()
            self.progress_bar.set(value)
            self.progress_percent_label.configure(text=f"Progress: {percent}%")

        self.current_task_label.configure(text=f"Current Task: {task}")
        self.current_chunk_label.configure(text=f"Current Chunk: {chunk_status}")

    def _is_model_loading_task(self, task: str) -> bool:
        normalized = task.lower()

        loading_keywords = [
            "loading asr model",
            "loading model",
            "downloading model",
            "loading hugging face",
            "loading whisper",
        ]

        return any(keyword in normalized for keyword in loading_keywords)

    def _start_indeterminate_progress(self):
        if self.is_progress_indeterminate:
            return

        try:
            self.progress_bar.configure(mode="indeterminate")
            self.progress_bar.start()
            self.is_progress_indeterminate = True
        except Exception:
            self.is_progress_indeterminate = False

    def _stop_indeterminate_progress_if_needed(self):
        if not self.is_progress_indeterminate:
            return

        try:
            self.progress_bar.stop()
            self.progress_bar.configure(mode="determinate")
        except Exception:
            pass

        self.is_progress_indeterminate = False

    def clear_temp_cache(self):
        if self.is_transcribing:
            messagebox.showwarning(
                "Busy",
                "Please wait until transcription is finished before clearing cache.",
            )
            return

        confirm = messagebox.askyesno(
            "Clear Temp Cache",
            "This will remove temporary files such as temp/ and __pycache__ folders.\n\nContinue?",
        )

        if not confirm:
            return

        removed_items = cleanup_temp_cache(".")

        self.log("=" * 80)
        self.log("Clear Temp Cache requested.")

        if removed_items:
            self.log(f"Removed {len(removed_items)} item(s):")
            for item in removed_items:
                self.log(f"- {item}")
        else:
            self.log("No temporary cache found.")

        self.log("=" * 80)

        messagebox.showinfo(
            "Temp Cache Cleared",
            f"Removed {len(removed_items)} item(s).",
        )

    def clear_model_cache(self):
        if self.is_transcribing:
            messagebox.showwarning(
                "Busy",
                "Please wait until transcription is finished before clearing model cache.",
            )
            return

        whisper_cache_dir = get_whisper_cache_dir()
        huggingface_cache_dir = get_huggingface_cache_dir()

        confirm = messagebox.askyesno(
            "Clear Model Cache",
            "This will clear loaded models from memory.\n\n"
            "It can also delete downloaded model files from disk:\n\n"
            f"OpenAI Whisper cache:\n{whisper_cache_dir}\n\n"
            f"Hugging Face / BELLE cache:\n{huggingface_cache_dir}\n\n"
            "If disk model cache is deleted, models will be downloaded again next time.\n\n"
            "Do you want to delete the disk model caches too?",
        )

        self.log("=" * 80)
        self.log("Clear Model Cache requested.")

        if confirm:
            summary = ModelManager.clear_model_cache(delete_disk_cache=True)
            self.log("Cleared in-memory model cache.")
            self.log(f"Removed memory model(s): {summary['removed_memory_models']}")

            if summary["removed_disk_items"]:
                self.log("Removed disk model cache:")
                for item in summary["removed_disk_items"]:
                    self.log(f"- {item}")
            else:
                self.log("No disk model cache found.")
        else:
            summary = ModelManager.clear_model_cache(delete_disk_cache=False)
            self.log("Cleared in-memory model cache only.")
            self.log(f"Removed memory model(s): {summary['removed_memory_models']}")

        self.log("=" * 80)

        messagebox.showinfo(
            "Model Cache Cleared",
            "Model cache cleanup completed.",
        )

    def set_status(self, status: str):
        self.status_label.configure(text=f"Status: {status}")

    def clear_log(self):
        self.log_box.delete("1.0", "end")
        self.log_line_count = 0
        self.log("Log cleared.")

    def log(self, message: str):
        self.log_box.insert("end", message + "\n")
        self.log_line_count += 1

        if self.log_line_count > MAX_LOG_LINES:
            self._trim_log()

        self.log_box.see("end")

    def _trim_log(self):
        """
        Keep the GUI log from growing forever.

        This prevents long media transcription from making the UI slow.
        """
        self.log_box.delete("1.0", f"{LOG_TRIM_LINES}.0")
        self.log_line_count = max(0, self.log_line_count - LOG_TRIM_LINES)

        self.log_box.insert(
            "1.0",
            f"[Log trimmed automatically. Showing latest {self.log_line_count} lines.]\n",
        )
        self.log_line_count += 1


def run_app():
    ctk.set_appearance_mode("System")
    ctk.set_default_color_theme("blue")

    app = MainWindow()
    app.mainloop()