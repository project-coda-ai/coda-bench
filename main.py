import json
import os
import random
from faster_whisper import WhisperModel
import speech_recognition as sr
import tempfile
import datetime
from enum import Enum, auto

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

# Load once (turbo model, matching C.O.D.A)
model = load_whisper_model()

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
    fname = transcription_file_name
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
        
def start_stt():
    # Capture audio
    recognizer = sr.Recognizer()
    mic = sr.Microphone()
    while True:
        print("Listening...")
        with mic as source:
            recognizer.adjust_for_ambient_noise(source)
            audio = recognizer.listen(source)

            # Convert to wav for Whisper
            wav_data = audio.get_wav_data(convert_rate=16000, convert_width=2)
            
            #save it temporarily
            temp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            temp.write(wav_data)
            temp.close()
            
            # transcribe it
            segments, info = model.transcribe(temp.name)
            text = " ".join(segment.text for segment in segments)
            
            os.unlink(temp.name)
            
            return text
        
def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")

    
def main():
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
                state = AppState.MAIN_MENU

    print("Exiting...")


main()
