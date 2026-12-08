
from pathlib import Path


# Store datasets inside backend/evaluation_data/
BACKEND_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = BACKEND_DIR / "evaluation_data"
CACHE_DIR = DATA_DIR / "hf_cache"

DATA_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _load_dataset(*args, **kwargs):
    from datasets import load_dataset

    return load_dataset(*args, **kwargs)


def save_dataset(dataset, name):
    destination = DATA_DIR / name
    dataset.save_to_disk(str(destination))
    print(f"Saved: {destination}")


def download_xnli():
    print("\nDownloading XNLI Hindi...")

    for split in ("validation", "test"):
        dataset = _load_dataset(
            "facebook/xnli",
            "hi",
            split=split,
            cache_dir=str(CACHE_DIR),
        )

        save_dataset(dataset, f"xnli_hi_{split}")
        print(f"{split}: {len(dataset)} examples")
        print(dataset[0])


def download_flores():
    print("\nDownloading FLORES English-Hindi...")

    dataset = _load_dataset(
        "facebook/flores",
        "eng_Latn-hin_Deva",
        split="dev",
        cache_dir=str(CACHE_DIR),
    )

    save_dataset(dataset, "flores_en_hi_dev")
    print(f"Examples: {len(dataset)}")
    print(dataset[0])


def download_miracl():
    print("\nDownloading MIRACL Hindi development data...")

    dataset = _load_dataset(
        "miracl/miracl",
        "hi",
        split="dev",
        cache_dir=str(CACHE_DIR),
        trust_remote_code=True,
    )

    save_dataset(dataset, "miracl_hi_dev")
    print(f"Queries: {len(dataset)}")
    print(dataset[0])


def download_halueval():
    print("\nDownloading HaluEval general...")

    dataset = _load_dataset(
        "pminervini/HaluEval",
        "general",
        split="data",
        cache_dir=str(CACHE_DIR),
    )

    save_dataset(dataset, "halueval_general")
    print(f"Examples: {len(dataset)}")
    print(dataset[0])


if __name__ == "__main__":
    download_xnli()
    download_miracl()
    download_halueval()

    # FLORES is gated. Download separately after accepting
    # the dataset access conditions on Hugging Face.
    print("\nInitial dataset downloads completed.")
