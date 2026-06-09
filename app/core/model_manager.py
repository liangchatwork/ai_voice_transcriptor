from typing import Callable, Dict, List, Optional
import gc

import torch
import whisper

from app.config.model_config import get_model_info
from app.core.audio_utils import get_media_duration
from app.core.cache_utils import cleanup_all_model_disk_caches


LogCallback = Optional[Callable[[str], None]]


class HuggingFaceWhisperWrapper:
    """
    Adapter that makes Hugging Face Whisper-like ASR pipeline behave similarly
    to openai-whisper's model.transcribe() API.

    Expected output format:
        {
            "language": "...",
            "text": "...",
            "segments": [
                {"start": 0.0, "end": 1.5, "text": "..."}
            ]
        }
    """

    def __init__(
        self,
        pipeline,
        model_id: str,
        device: str,
        log_callback: LogCallback = None,
    ):
        self.pipeline = pipeline
        self.model_id = model_id
        self.device = device
        self.log_callback = log_callback

    def _log(self, message: str):
        if self.log_callback:
            self.log_callback(message)

    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None,
        task: str = "transcribe",
        verbose: bool = False,
        fp16: bool = False,
    ) -> Dict:
        """
        Transcribe one audio chunk.

        This method intentionally accepts openai-whisper-like arguments so that
        the rest of the app can call both backends through the same interface.
        """
        generate_kwargs = {}

        hf_language = self._map_language_for_hf_whisper(language)

        if hf_language:
            generate_kwargs["language"] = hf_language

        if task:
            generate_kwargs["task"] = task

        try:
            result = self.pipeline(
                str(audio_path),
                return_timestamps=True,
                generate_kwargs=generate_kwargs,
            )
        except TypeError:
            result = self.pipeline(
                str(audio_path),
                return_timestamps=True,
            )

        return self._convert_pipeline_result(
            result=result,
            audio_path=audio_path,
            requested_language=language,
        )

    def _map_language_for_hf_whisper(self, language: Optional[str]) -> Optional[str]:
        """
        Hugging Face Whisper usually accepts language names more reliably than
        short codes in generate_kwargs.

        App language codes:
            zh -> chinese
            en -> english
            None -> auto
        """
        if not language:
            return None

        normalized = language.lower().strip()

        mapping = {
            "zh": "chinese",
            "zh-tw": "chinese",
            "chinese": "chinese",
            "en": "english",
            "eng": "english",
            "english": "english",
        }

        return mapping.get(normalized, normalized)

    def _convert_pipeline_result(
        self,
        result: Dict,
        audio_path: str,
        requested_language: Optional[str],
    ) -> Dict:
        """
        Convert Hugging Face ASR pipeline output into openai-whisper-like output.
        """
        text = str(result.get("text", "")).strip()
        chunks = result.get("chunks", [])

        segments: List[Dict] = []

        for chunk in chunks:
            chunk_text = str(chunk.get("text", "")).strip()
            timestamp = chunk.get("timestamp")

            if not chunk_text:
                continue

            start, end = self._parse_timestamp(timestamp)

            if start is None or end is None:
                continue

            if end <= start:
                end = start + 0.1

            segments.append(
                {
                    "start": float(start),
                    "end": float(end),
                    "text": chunk_text,
                }
            )

        if not segments and text:
            duration = get_media_duration(str(audio_path))

            if duration is None or duration <= 0:
                duration = 0.1

            segments.append(
                {
                    "start": 0.0,
                    "end": float(duration),
                    "text": text,
                }
            )

        return {
            "language": requested_language or "auto",
            "text": text,
            "segments": segments,
        }

    def _parse_timestamp(self, timestamp):
        """
        Parse Hugging Face timestamp output.

        Common forms:
            (0.0, 1.2)
            [0.0, 1.2]
            None
            (0.0, None)
        """
        if not timestamp:
            return None, None

        if not isinstance(timestamp, (list, tuple)):
            return None, None

        if len(timestamp) < 2:
            return None, None

        start = timestamp[0]
        end = timestamp[1]

        if start is None or end is None:
            return None, None

        try:
            return float(start), float(end)
        except (TypeError, ValueError):
            return None, None


class ModelManager:
    """
    Manage ASR model selection and model loading.

    Current implementation:
        - openai-whisper backend
        - Hugging Face Transformers backend for BELLE-2 Chinese Whisper models
    """

    _model_cache = {}

    def __init__(
        self,
        model_name: str,
        device_mode: str = "auto",
        log_callback: LogCallback = None,
    ):
        self.model_name = model_name
        self.device_mode = device_mode
        self.log_callback = log_callback

        self.model_info = get_model_info(model_name)
        self.model_id = self.model_info["model_id"]
        self.backend = self.model_info["backend"]
        self.implemented = self.model_info.get("implemented", False)

    def _log(self, message: str):
        if self.log_callback:
            self.log_callback(message)

    def get_model_info(self) -> dict:
        return self.model_info

    def get_device(self) -> str:
        """
        Resolve device from device_mode.

        device_mode:
            auto -> cuda if available, otherwise cpu
            cpu  -> cpu
            cuda -> cuda, requires torch CUDA support
        """
        mode = self.device_mode.lower().strip()

        if mode == "cpu":
            return "cpu"

        if mode in {"cuda", "gpu"}:
            if not torch.cuda.is_available():
                raise RuntimeError(
                    "CUDA/GPU was selected, but torch.cuda.is_available() is False. "
                    "Please install CUDA-enabled PyTorch or choose CPU/Auto."
                )
            return "cuda"

        if mode == "auto":
            return "cuda" if torch.cuda.is_available() else "cpu"

        raise ValueError(f"Unknown device mode: {self.device_mode}")

    def get_device_report(self) -> str:
        """
        Return readable device information for log/UI.
        """
        cuda_available = torch.cuda.is_available()

        if cuda_available:
            gpu_name = torch.cuda.get_device_name(0)
            torch_cuda = torch.version.cuda
            return (
                f"CUDA available: True | "
                f"GPU: {gpu_name} | "
                f"PyTorch CUDA: {torch_cuda}"
            )

        return "CUDA available: False | Running on CPU"

    def load_model(self):
        """
        Load and cache ASR model.

        Returns:
            loaded model object or backend wrapper
        """
        if not self.implemented:
            raise NotImplementedError(
                f"Model '{self.model_name}' is listed but not implemented yet."
            )

        device = self.get_device()
        cache_key = f"{self.backend}:{self.model_id}:{device}"

        if cache_key in self._model_cache:
            self._log(f"Using cached model: {self.model_name}")
            self._log(f"Device: {device}")
            return self._model_cache[cache_key]

        self._log(f"Loading model: {self.model_name}")
        self._log(f"Backend: {self.backend}")
        self._log(f"Model ID: {self.model_id}")
        self._log(f"Device mode: {self.device_mode}")
        self._log(self.get_device_report())
        self._log(f"Resolved device: {device}")

        if self.backend == "openai_whisper":
            model = self._load_openai_whisper_model(device=device)
        elif self.backend == "huggingface_transformers":
            model = self._load_huggingface_transformers_model(device=device)
        else:
            raise NotImplementedError(
                f"Backend '{self.backend}' is not implemented yet."
            )

        self._model_cache[cache_key] = model
        self._log("Model loaded successfully.")

        return model

    def _load_openai_whisper_model(self, device: str):
        """
        Load official OpenAI Whisper model.
        """
        model = whisper.load_model(
            self.model_id,
            device=device,
        )

        return model

    def _load_huggingface_transformers_model(self, device: str):
        """
        Load Hugging Face Transformers ASR model.

        This is used for BELLE-2 Whisper models.
        """
        try:
            from transformers import (
                AutoModelForSpeechSeq2Seq,
                AutoProcessor,
                pipeline,
            )
        except ImportError as exc:
            raise ImportError(
                "Hugging Face backend requires additional packages. "
                "Please run: pip install transformers accelerate safetensors"
            ) from exc

        torch_dtype = torch.float16 if device == "cuda" else torch.float32
        pipeline_device = 0 if device == "cuda" else -1

        self._log("Loading Hugging Face processor...")
        processor = AutoProcessor.from_pretrained(
            self.model_id,
        )

        self._log("Loading Hugging Face model weights...")
        self._log("This may take a while on first run because the model must be downloaded.")

        model = AutoModelForSpeechSeq2Seq.from_pretrained(
            self.model_id,
            torch_dtype=torch_dtype,
            low_cpu_mem_usage=True,
            use_safetensors=True,
        )

        model.to(device)

        self._log("Creating Hugging Face ASR pipeline...")

        asr_pipeline = pipeline(
            task="automatic-speech-recognition",
            model=model,
            tokenizer=processor.tokenizer,
            feature_extractor=processor.feature_extractor,
            torch_dtype=torch_dtype,
            device=pipeline_device,
        )

        return HuggingFaceWhisperWrapper(
            pipeline=asr_pipeline,
            model_id=self.model_id,
            device=device,
            log_callback=self.log_callback,
        )

    @classmethod
    def clear_loaded_models(cls) -> int:
        """
        Clear in-memory loaded model cache.

        Returns:
            Number of cached models removed from memory.
        """
        count = len(cls._model_cache)

        cls._model_cache.clear()

        gc.collect()

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()

        return count

    @classmethod
    def clear_model_cache(cls, delete_disk_cache: bool = False) -> dict:
        """
        Clear model cache.

        Args:
            delete_disk_cache:
                If True, also delete local model cache files.

        Returns:
            Summary dict.
        """
        removed_memory_models = cls.clear_loaded_models()
        removed_disk_items = []

        if delete_disk_cache:
            removed_disk_items = cleanup_all_model_disk_caches()

        return {
            "removed_memory_models": removed_memory_models,
            "removed_disk_items": removed_disk_items,
        }