import json
import os
import random
from faster_whisper import WhisperModel
import speech_recognition as sr
import tempfile
import datetime
from enum import Enum, auto
import glob
from pathlib import Path
import requests
import time
import subprocess
import venv
import atexit

class AppState(Enum):
    MAIN_MENU = auto()
    RECORD_INTENT = auto()
    INTENT_MENU = auto()
    PREVIEW_DATASET = auto()
    EVALUATE_CLASSIFIER = auto()
    QUIT = auto()
    
def load_whisper_model():
    attempts = [
        ("turbo", "cuda", "float16"),
        ("small", "cpu", "int8"),
        ("base", "cpu", "int8")
    ]

    for name, device, compute_type in attempts:
        try:
            print(f"Loading Whisper {name} on {device}...")

            model = WhisperModel(
                name,
                device=device,
                compute_type=compute_type
            )

            return model

        except Exception as error:
            print(f"Failed to load {name}: {error}")

    raise RuntimeError("Unable to load a Whisper model.")

# Load Whisper only when recording is requested
model = None

version = "0.1.0"
current_datetime = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
transcription_file_name = f"transcription_data_{current_datetime}.json"

used_scenarios = []

def load_menu(last_picked: str | None):
    clear_screen()

    while True:
        print(f"----------------<C.O.D.A Bench v{version}>----------------")
        print(f"Session recordings: {len(used_scenarios)}")
        print()
        print("[1] Select intent to record")
        print("[2] Continue recording")
        print("[3] Preview dataset")
        print("[4] Evaluate classifier")
        print("[5] Quit")

        menu_option = input("Select an option: ").strip().lower()

        match menu_option:
            case "1" | "one":
                return AppState.RECORD_INTENT, None

            case "2" | "two":
                if last_picked is not None:
                    return AppState.RECORD_INTENT, last_picked

                print("No previous session found.")

            case "3" | "three":
                return AppState.PREVIEW_DATASET, last_picked

            case "4" | "four":
                return AppState.EVALUATE_CLASSIFIER, last_picked

            case "5" | "five":
                return AppState.QUIT, last_picked

            case _:
                print("Invalid entry, try again.")

def record_intent(last_picked:str | None):
    global used_scenarios
    with open("intents.json", "r", encoding="utf-8") as intents_file:
        intents = json.load(intents_file)
        
    intent_keys = []
    if last_picked is None:
        clear_screen()
        print("----------------<Available Intents>----------------")
        for i, (key, value) in enumerate(intents.items(), start=1):
            intent_keys.append(key)
            print(f"[{i}] {value['name']}")
        while True: 
            selected = input("Select an intent to record: ")
            if selected.isdigit():
                index = int(selected) - 1
                if 0 <= index < len(intent_keys):
                    selected_key = intent_keys[index]
                    break
            print("Invalid selection, try again.")
    else:
        selected_key = last_picked
    
    clear_screen()
    print(f"You selected: {intents[selected_key]['name']}")
    available = [s for s in intents[selected_key]["scenarios"] if s not in used_scenarios]
    if not available:
        print("All scenarios recorded for this intent, please choose another")
        return AppState.RECORD_INTENT, None

    scenario = random.choice(available)
    print(f"Scenario: {scenario}")
    response = start_stt()

    print(f"You said: {response}")
    
    while True:
        choice = input("[1] Save  [2] Delete and try again: ")
        if choice == "1":
            save_recording(selected_key, response, scenario)
            used_scenarios.append(scenario)
            print("Saved!")
            return AppState.INTENT_MENU, selected_key
        elif choice == "2":
            response = start_stt()
            print(f"You said: {response}")
        else:
            print("Invalid, pick 1 or 2.")
            
def save_recording(intent:str, response:str, scenario:str):
    fname = Path("datasets") / transcription_file_name
    # create json structure
    recording = {
        "intent": intent,
        "response": response.strip(),
        "scenario": scenario
    }
    # create each session, but don't create one each run
    if os.path.exists(fname):
        #read existing filename and append new data
        with open(fname, "r") as f:
            loaded = json.load(f)
        loaded.append(recording)
    else:
        #create new json
        loaded = [recording]
        
    #overwrite/create a new file
    with open (fname, "w") as f:
        json.dump(loaded, f, indent=4)

def intent_menu(last_picked: str | None):
    clear_screen()
    while True:
        print(f"----------------<C.O.D.A Bench v{version}>----------------")
        print(f"Session recordings: {len(used_scenarios)}")
        print()
        print("[Q] Record another variation of this intent")
        print("[W] Delete your last recording")
        print("[E] Choose another intent from the list")
        print("[X] Return to the main menu")

        menu_option = input("Select an option: ").strip().lower()

        match menu_option:
            case "q":
                return AppState.RECORD_INTENT, last_picked

            case "w":
                print(f"Not implemented yet. Please manually remove it from the transcription file named: {transcription_file_name}")

            case "e":
                return AppState.RECORD_INTENT, None

            case "x":
                return AppState.MAIN_MENU, last_picked

            case _:
                print("Invalid entry, please pick Q, W, E or X.")
                    
def create_json_file(file_name:str):
    #create a file based on a passed in string
    with open(file_name, "w") as outfile:
        json.dump("data to be dumped", outfile)
        
def create_datasets_folder(folder_name:str):
    dataset_dir = Path(folder_name)
    dataset_dir.mkdir(exist_ok=True)
        
def start_stt():
    global model

    # Load Whisper if it hasn't already been loaded
    if model is None:
        model = load_whisper_model()

    # Capture audio
    recognizer = sr.Recognizer()
    mic = sr.Microphone()

    while True:
        print("Listening...")

        with mic as source:
            recognizer.adjust_for_ambient_noise(source)
            audio = recognizer.listen(source)

            # Convert to wav for Whisper
            wav_data = audio.get_wav_data(
                convert_rate=16000,
                convert_width=2
            )

            # Save temporarily
            temp = tempfile.NamedTemporaryFile(
                suffix=".wav",
                delete=False
            )
            temp.write(wav_data)
            temp.close()

            # Transcribe audio
            segments, info = model.transcribe(temp.name)
            text = " ".join(segment.text for segment in segments)

            os.unlink(temp.name)

            return text
        
def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")

def select_dataset() -> Path | None:
    files = list(Path("datasets").glob("*.json"))

    for i, file in enumerate(files, start=1):
        print(f"[{i}] {file.name}")

    if len(files) > 0:
        while True:
            chosen_set = input(
                "Please enter the number of the dataset to evaluate: "
            ).strip()

            try:
                selected = int(chosen_set)

                if 1 <= selected <= len(files):
                    return files[selected - 1]

                print("Dataset number out of range. Try again...")

            except ValueError:
                print("That's not a valid dataset. Try again...")
    else:
        print("No datasets found, please check folder...")
        return None
            
# Arbiter configuration (override with environment variables if needed)
ARBITER_URL = "http://localhost:8000"
ARBITER_DEVICE = os.getenv("ARBITER_DEVICE", "cpu")
ARBITER_PROCESS = None


def arbiter_health():
    try:
        response = requests.get(f"{ARBITER_URL}/health", timeout=2)
        response.raise_for_status()
        data = response.json()
        return data if isinstance(data, dict) else None
    except (requests.RequestException, ValueError):
        return None


def stop_arbiter():
    global ARBITER_PROCESS
    if ARBITER_PROCESS is not None and ARBITER_PROCESS.poll() is None:
        ARBITER_PROCESS.terminate()
        try:
            ARBITER_PROCESS.wait(timeout=5)
        except subprocess.TimeoutExpired:
            ARBITER_PROCESS.kill()
            ARBITER_PROCESS.wait()
    ARBITER_PROCESS = None


atexit.register(stop_arbiter)


def prepare_arbiter():
    override = os.getenv("ARBITER_EXECUTABLE")
    if override:
        return override

    root = Path.home() / "arbiter-coda-bench"
    root.mkdir(parents=True, exist_ok=True)
    env_dir = root / ".venv"
    bin_dir = env_dir / ("Scripts" if os.name == "nt" else "bin")
    python = bin_dir / ("python.exe" if os.name == "nt" else "python")
    executable = bin_dir / ("arbiter.exe" if os.name == "nt" else "arbiter")

    if not python.is_file():
        print(f"Creating Arbiter environment: {env_dir}")
        venv.EnvBuilder(with_pip=True).create(env_dir)

    if not executable.is_file():
        print("Installing Arbiter (first run only)...")
        subprocess.run(
            [str(python), "-m", "pip", "install", "spectral-arbiter[serve]"],
            check=True,
        )

    if not executable.is_file():
        raise RuntimeError("Arbiter executable missing after installation.")
    return str(executable)


def ensure_arbiter_running():
    global ARBITER_PROCESS
    health = arbiter_health()
    if health is not None and health.get("loaded") is True:
        print("Arbiter is already running.")
        return True

    if health is None and (ARBITER_PROCESS is None or ARBITER_PROCESS.poll() is not None):
        try:
            command = prepare_arbiter()
        except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
            print(f"Unable to prepare Arbiter: {error}")
            return False
        print(f"Starting Arbiter on {ARBITER_DEVICE}...")
        try:
            ARBITER_PROCESS = subprocess.Popen(
                [command, "serve", "--port", "8000", "--device", ARBITER_DEVICE],
                creationflags=subprocess.CREATE_NEW_CONSOLE if os.name == "nt" else 0,
            )
        except OSError as error:
            print(f"Unable to launch Arbiter: {error}")
            return False

    print("Waiting for Arbiter to load...")
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        health = arbiter_health()
        if health is not None and health.get("loaded") is True:
            print("Arbiter is ready.")
            return True
        if ARBITER_PROCESS is not None and ARBITER_PROCESS.poll() is not None:
            print(f"Arbiter exited with code {ARBITER_PROCESS.returncode}.")
            return False
        time.sleep(1)
    print("Arbiter did not become ready within 600 seconds.")
    stop_arbiter()
    return False


def evalute_dataset(dataset:Path):
    clear_screen()
    with open(dataset, "r", encoding="utf-8") as f:
        recordings = json.load(f)
        print(f"Loaded {len(recordings)} recordings.")
        
        criteria = load_criteria()
        url = f"{ARBITER_URL}/decide"

        for recording in recordings[:10]:
            payload = {
                "context": recording["response"],
                "instruction": "Identify the user's intended command",
                "question_type": "choice",
                "criteria": criteria
            }
            # Measure request and response time
            start = time.perf_counter()
            try:
                r = requests.post(url, json=payload, timeout=180)
                r.raise_for_status()
                result = r.json()
            except (requests.RequestException, ValueError) as error:
                print(f"Arbiter request failed: {error}")
                return
            latency = (time.perf_counter() - start) * 1000

            print(f"Transcription: {recording['response']}")
            print(f"Expected: {recording['intent']}")
            print(f"Predicted: {result['selected_key']}")
            print(f"Confidence: {result['confidence']:.2%}")
            print(f"Latency: {latency:.2f} ms")
            print()

def load_criteria():
    with open("intents.json", "r", encoding="utf-8") as f:
        intents = json.load(f)

    criteria = {}

    # Iterate through intents
    for key, value in intents.items():
        # Add each intent key and its description to criteria
        criteria[key] = value["description"]
    print(f"Loaded {len(criteria)} intent criteria.")
    return criteria

def classify_speech():
    #todo:
    # -let user select dataset
    dataset = select_dataset()
    # - load it and do evaluation through arbiter
    if dataset and ensure_arbiter_running():
        evalute_dataset(dataset)
    input("Press any key to continue...")
    
def main():
    create_datasets_folder("datasets")
    state = AppState.MAIN_MENU
    last_picked = None

    while state != AppState.QUIT:
        match state:
            case AppState.MAIN_MENU:
                state, last_picked = load_menu(last_picked)

            case AppState.RECORD_INTENT:
                state, last_picked = record_intent(last_picked)

            case AppState.INTENT_MENU:
                state, last_picked = intent_menu(last_picked)

            case AppState.PREVIEW_DATASET:
                print("Starting preview...")
                state = AppState.MAIN_MENU

            case AppState.EVALUATE_CLASSIFIER:
                print("Starting classifier evaluation...")
                classify_speech()
                state = AppState.MAIN_MENU

    print("Exiting...")


main()