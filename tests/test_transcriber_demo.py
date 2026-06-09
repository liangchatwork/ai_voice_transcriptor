from pathlib import Path

from app.core.transcriber import Transcriber


def main():
    sample_file = Path("samples/demo.wav")

    # Create a fake sample file for pipeline testing.
    # At this stage, transcriber.py only checks whether the file exists.
    sample_file.parent.mkdir(parents=True, exist_ok=True)
    sample_file.touch(exist_ok=True)

    transcriber = Transcriber(model_name="Best Chinese Quality")

    result = transcriber.transcribe_to_srt(
        input_file=str(sample_file),
        output_folder="outputs",
        output_filename="transcriber_demo.srt",
    )

    print("success:", result.success)
    print("message:", result.message)
    print("output:", result.output_path)


if __name__ == "__main__":
    main()