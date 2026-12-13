# AI Desk Buddy

AI Desk Buddy is a voice-controlled desktop companion for students, built by Team 40 for Columbia University’s EECS E4764 Artificial Intelligence of Things course. A Raspberry Pi observes desk activity through a webcam and listens for spoken commands through its microphone. A Feather ESP32 drives a small OLED that shows Buddy’s animated eyes, a clock, or a summary of the study session.

[Project report](project_website/index.html) · [Raspberry Pi setup and operation](station/README.md) · [OLED firmware](station/feather/)

![System diagram showing camera and microphone inputs, Raspberry Pi processing, and the Feather ESP32 OLED display](project_website/images/ai-desk-buddy-system.svg)

## Using Buddy

On a configured Pi, the Desk Buddy service starts at boot. Once the microphone is ready, the English Vosk recognizer runs locally. Voice commands continue to work with the browser dashboard closed.

| Say | What happens |
| --- | --- |
| **Start** | Starts activity detection. The Pi uses face, posture, presence, and phone cues to track time spent focused, using a phone, or away from the desk. |
| **Clock** | Shows the time on the OLED. |
| **Game** | Opens the star-catching game. Move your hand left or right to guide the on-screen paddle under falling stars. Say **Stop game** to exit. |
| **Fishing** | Opens the fishing game. |
| **Music** | Listens for seven seconds, estimates the beat, and displays the tempo and a matching expression. |
| **Home** | Returns to Buddy’s animated eyes. |

The [station guide](station/README.md) covers installation, calibration, and voice commands. The [station firmware](station/feather/feather.ino) receives display updates over USB serial. To read the illustrated report locally, open `project_website/index.html` in a browser.

## Vision experiments

The root-level Python scripts, recordings, and trained classifiers document the earlier desktop experiments. In a single-participant evaluation, the schema-3 classifier correctly labeled 75.1% of held-out frames overall. The score describes raw predictions from that experiment. The deployed station’s voice recognition and end-to-end behavior require separate evaluation.

- [Dataset and evaluation](DATASET.md) documents the recordings, session split, and model limitations.
- [Desktop experiment guide](VISION_EXPERIMENTS.md) preserves the original collection, training, live prediction, and early hardware instructions.
