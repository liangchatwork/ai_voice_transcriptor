from pathlib import Path
from typing import Callable, Dict, List, Optional

from app.core.audio_utils import get_media_duration, validate_input_file
from app.core.chunk_utils import AudioChunk, cleanup_audio_chunks, create_audio_chunks
from app.core.model_manager import ModelManager
from app.core.subtitle_writer import write_srt
from app.core.zh_tw_segmenter import segment_asr_segments


LogCallback = Optional[Callable[[str], None]]
ProgressCallback = Optional[Callable[[float, str, str], None]]


class TranscriptionResult:
    """
    Simple result object for transcription workflow.
    """

    def __init__(self, success: bool, output_path: str = "", message: str = ""):
        self.success = success
        self.output_path = output_path
        self.message = message


class Transcriber:
    """
    Main controller for the transcription workflow.
    """

    def __init__(
        self,
        model_name: str = "Official Whisper Large v3",
        language_code: Optional[str] = "zh",
        language_display: str = "zh-TW",
        device_mode: str = "auto",
        log_callback: LogCallback = None,
        progress_callback: ProgressCallback = None,
        chunk_seconds: float = 30.0,
        overlap_seconds: float = 2.0,
    ):
        self.model_name = model_name
        self.language_code = language_code
        self.language_display = language_display
        self.device_mode = device_mode
        self.log_callback = log_callback
        self.progress_callback = progress_callback
        self.chunk_seconds = chunk_seconds
        self.overlap_seconds = overlap_seconds

    def _log(self, message: str):
        if self.log_callback:
            self.log_callback(message)

    def _progress(self, value: float, task: str, chunk_status: str = ""):
        """
        Report progress to GUI.

        value:
            0.0 ~ 1.0
        task:
            human-readable current task
        chunk_status:
            current chunk status, for example "Chunk 2/8"
        """
        value = max(0.0, min(1.0, value))

        if self.progress_callback:
            self.progress_callback(value, task, chunk_status)

    def transcribe_to_srt(
        self,
        input_file: str,
        output_folder: str,
        output_filename: Optional[str] = None,
    ) -> TranscriptionResult:
        """
        Convert input audio/video file to SRT subtitle file.
        """
        try:
            self._progress(0.0, "Starting transcription...", "-")

            input_path = Path(input_file)

            self._progress(0.02, "Validating input file...", "-")
            self._log("Validating input file...")
            validate_input_file(str(input_path))
            self._log("Input file validation passed.")

            output_dir = Path(output_folder)
            output_dir.mkdir(parents=True, exist_ok=True)

            if not output_filename:
                output_filename = input_path.stem

            if not output_filename.lower().endswith(".srt"):
                output_filename += ".srt"

            output_path = output_dir / output_filename

            duration = get_media_duration(str(input_path))
            if duration is not None:
                self._log(f"Media duration: {duration:.2f} seconds")
                estimated_chunks = self._estimate_chunk_count(duration)
                self._log(f"Estimated chunks: {estimated_chunks}")
            else:
                self._log("Media duration: unknown")

            self._log("Starting chunk-based ASR transcription...")
            self._log(f"Chunk size: {self.chunk_seconds:.0f} seconds")
            self._log(f"Chunk overlap: {self.overlap_seconds:.0f} seconds")
            self._log(f"Requested language: {self.language_display}")
            self._log(f"Backend language code: {self.language_code if self.language_code else 'auto'}")
            self._log(f"Requested device mode: {self.device_mode}")

            raw_segments = self._run_chunked_asr(input_path)
            raw_segments = self._merge_close_segments(raw_segments)

            self._log(f"ASR completed. Raw segments after cleanup: {len(raw_segments)}")

            if not raw_segments:
                self._progress(0.96, "No speech detected. Writing empty SRT...", "Saving output")
                self._log("No speech segments detected. Writing an empty SRT file.")
                saved_path = write_srt([], str(output_path))
                self._log(f"Empty SRT file saved: {saved_path}")
                self._progress(1.0, "Completed with no speech detected", "Done")

                return TranscriptionResult(
                    success=True,
                    output_path=saved_path,
                    message="Transcription completed, but no speech segments were detected.",
                )

            self._progress(0.88, "Running subtitle segmentation...", "Post-processing")
            self._log("Running subtitle segmentation...")
            subtitle_segments = segment_asr_segments(
                raw_segments,
                max_chars=24,
            )
            self._log(f"Subtitle segments generated: {len(subtitle_segments)}")

            for index, segment in enumerate(subtitle_segments, start=1):
                preview = segment["text"].strip().replace("\n", " ")
                if len(preview) > 80:
                    preview = preview[:80] + "..."

                self._log(
                    f"SRT segment {index}: "
                    f"{segment['start']:.2f}s -> {segment['end']:.2f}s | {preview}"
                )

            self._progress(0.96, "Writing SRT file...", "Saving output")
            self._log("Writing SRT file...")
            saved_path = write_srt(
                subtitle_segments,
                str(output_path),
            )
            self._log(f"SRT file saved: {saved_path}")

            self._progress(1.0, "Completed", "Done")

            return TranscriptionResult(
                success=True,
                output_path=saved_path,
                message="Transcription completed successfully.",
            )

        except Exception as exc:
            self._progress(0.0, "Failed", "Error")
            return TranscriptionResult(
                success=False,
                message=f"Transcription failed: {exc}",
            )

    def _estimate_chunk_count(self, duration: float) -> int:
        if duration <= 0:
            return 1

        return max(1, int((duration + self.chunk_seconds - 1) // self.chunk_seconds))

    def _run_chunked_asr(self, input_path: Path) -> List[Dict]:
        """
        Run ASR by splitting the input file into audio chunks.
        """
        chunks: List[AudioChunk] = []

        try:
            self._progress(0.05, "Preparing temporary audio chunks...", "-")
            self._log("Preparing temporary audio chunks...")
            chunks = create_audio_chunks(
                input_file=str(input_path),
                chunk_seconds=self.chunk_seconds,
                overlap_seconds=self.overlap_seconds,
                temp_root="temp",
                sample_rate=16000,
            )
            self._log(f"Audio chunks created: {len(chunks)}")

            self._progress(0.12, "Loading ASR model...", "-")
            model_manager = ModelManager(
                self.model_name,
                device_mode=self.device_mode,
                log_callback=self.log_callback,
            )
            model = model_manager.load_model()
            device = model_manager.get_device()

            raw_segments: List[Dict] = []

            total_chunks = max(len(chunks), 1)

            for chunk in chunks:
                chunk_progress_start = 0.12
                chunk_progress_end = 0.85
                chunk_progress_span = chunk_progress_end - chunk_progress_start
                current_progress = chunk_progress_start + (
                    (chunk.index - 1) / total_chunks
                ) * chunk_progress_span

                self._progress(
                    current_progress,
                    f"Processing chunk {chunk.index}/{chunk.total}",
                    f"{chunk.keep_start:.2f}s → {chunk.keep_end:.2f}s",
                )

                self._log("-" * 60)
                self._log(f"Processing chunk {chunk.index}/{chunk.total}")
                self._log(
                    f"Actual audio range: "
                    f"{chunk.actual_start:.2f}s -> {chunk.actual_end:.2f}s"
                )
                self._log(
                    f"Keep range: "
                    f"{chunk.keep_start:.2f}s -> {chunk.keep_end:.2f}s"
                )
                self._log(f"Chunk file: {chunk.path}")

                transcribe_kwargs = {
                    "task": "transcribe",
                    "verbose": False,
                    "fp16": device == "cuda",
                }

                if self.language_code:
                    transcribe_kwargs["language"] = self.language_code

                result = model.transcribe(
                    str(chunk.path),
                    **transcribe_kwargs,
                )

                chunk_segments = self._convert_chunk_result_to_segments(
                    result=result,
                    chunk=chunk,
                )

                if not chunk_segments:
                    self._log(f"Chunk {chunk.index}/{chunk.total}: no speech detected.")
                else:
                    for segment in chunk_segments:
                        raw_segments.append(segment)

                        preview = segment["text"].strip().replace("\n", " ")
                        if len(preview) > 80:
                            preview = preview[:80] + "..."

                        self._log(
                            f"Raw segment kept: "
                            f"{segment['start']:.2f}s -> {segment['end']:.2f}s | {preview}"
                        )

                completed_progress = chunk_progress_start + (
                    chunk.index / total_chunks
                ) * chunk_progress_span

                self._progress(
                    completed_progress,
                    f"Completed chunk {chunk.index}/{chunk.total}",
                    f"{chunk.keep_start:.2f}s → {chunk.keep_end:.2f}s",
                )

            self._log("-" * 60)
            self._progress(0.85, "Finished ASR chunks", "Cleaning up")

            return raw_segments

        finally:
            if chunks:
                self._log("Cleaning temporary audio chunks...")
                cleanup_audio_chunks(chunks)
                self._log("Temporary audio chunks cleaned.")

    def _convert_chunk_result_to_segments(
        self,
        result: Dict,
        chunk: AudioChunk,
    ) -> List[Dict]:
        """
        Convert one Whisper chunk result into global-timeline raw segments.
        """
        output_segments: List[Dict] = []

        detected_language = result.get("language")
        if detected_language:
            self._log(f"Detected language for chunk {chunk.index}: {detected_language}")

        for segment in result.get("segments", []):
            text = str(segment.get("text", "")).strip()

            if not text:
                continue

            relative_start = float(segment.get("start", 0.0))
            relative_end = float(segment.get("end", 0.0))

            absolute_start = chunk.actual_start + relative_start
            absolute_end = chunk.actual_start + relative_end

            absolute_start = max(chunk.actual_start, absolute_start)
            absolute_end = min(chunk.actual_end, absolute_end)

            if absolute_end <= absolute_start:
                absolute_end = min(chunk.actual_end, absolute_start + 0.1)

            midpoint = (absolute_start + absolute_end) / 2

            is_last_chunk = chunk.index == chunk.total

            if is_last_chunk:
                should_keep = chunk.keep_start <= midpoint <= chunk.keep_end
            else:
                should_keep = chunk.keep_start <= midpoint < chunk.keep_end

            if not should_keep:
                preview = text.replace("\n", " ")
                if len(preview) > 60:
                    preview = preview[:60] + "..."

                self._log(
                    f"Raw segment skipped by overlap cleanup: "
                    f"{absolute_start:.2f}s -> {absolute_end:.2f}s | {preview}"
                )
                continue

            output_segments.append(
                {
                    "start": absolute_start,
                    "end": absolute_end,
                    "text": text,
                }
            )

        return output_segments

    def _merge_close_segments(
        self,
        segments: List[Dict],
        max_gap: float = 0.05,
    ) -> List[Dict]:
        """
        Cleanup tiny overlaps or unstable boundaries after chunk merging.
        """
        if not segments:
            return []

        sorted_segments = sorted(segments, key=lambda item: (item["start"], item["end"]))
        cleaned: List[Dict] = []

        for segment in sorted_segments:
            current = {
                "start": float(segment["start"]),
                "end": float(segment["end"]),
                "text": str(segment["text"]).strip(),
            }

            if not current["text"]:
                continue

            if not cleaned:
                cleaned.append(current)
                continue

            previous = cleaned[-1]

            same_text = current["text"] == previous["text"]
            start_diff = abs(current["start"] - previous["start"])
            end_diff = abs(current["end"] - previous["end"])

            if same_text and start_diff < 1.0 and end_diff < 1.0:
                self._log(f"Duplicate segment removed: {current['text']}")
                continue

            if current["start"] < previous["end"]:
                if current["end"] <= previous["end"] + max_gap:
                    self._log(f"Overlapped segment skipped: {current['text']}")
                    continue

                current["start"] = previous["end"]

            if current["end"] <= current["start"]:
                current["end"] = current["start"] + 0.1

            cleaned.append(current)

        return cleaned