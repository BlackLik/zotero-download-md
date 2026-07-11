from importlib.resources import files


def load_prompt() -> str:
    try:
        return files("src.prompts").joinpath("page_to_md.txt").read_text(encoding="utf-8")
    except (FileNotFoundError, ModuleNotFoundError) as err:
        msg = (
            "Prompt file 'page_to_md.txt' not found in src/prompts. "
            "This file is required for document conversion prompts."
        )
        raise FileNotFoundError(msg) from err
