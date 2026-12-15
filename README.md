# AI Desk Buddy

AI Desk Buddy is a voice-controlled desktop companion for students, built by Team 40 for Columbia University’s EECS E4764 Artificial Intelligence of Things course. A Raspberry Pi observes desk activity through a webcam and listens for spoken commands through its microphone. A Feather ESP32 drives a small OLED that shows Buddy’s animated eyes, a clock, or a summary of the study session.

[Project report](project_website/README.md) · [Demo video](https://youtu.be/SolK6DYESYM) · [Raspberry Pi setup and operation](station/README.md) · [OLED firmware](station/feather/)

![System diagram showing camera and microphone inputs, Raspberry Pi processing, and the Feather ESP32 OLED display](project_website/images/ai-desk-buddy-system.svg)

## Using Buddy

On a configured Pi, the Desk Buddy service starts at boot. Once the microphone is ready, the English Vosk recognizer runs locally. Voice commands continue to work with the browser dashboard closed.

| Say | What happens |
| --- | --- |
| **Start** | Starts activity detection. The Pi uses face, posture, presence, and phone cues to track time spent focused, using a phone, or away from the desk. |
| **Pause** | Pauses activity tracking while voice control stays available. |
| **Status** | Shows the current session totals on the OLED. |
| **Clock** | Shows the time on the OLED. |
| **Game** | Opens the star-catching game. Move your hand left or right to guide the on-screen paddle under falling stars. Say **Stop game** to exit. |
| **Fishing** | Opens the fishing game. |
| **Music** | Listens for seven seconds, estimates the beat, and displays the tempo and a matching expression. |
| **Home** | Returns to Buddy’s animated eyes. |

The [station guide](station/README.md) covers installation, calibration, and voice commands. The [station firmware](station/feather/feather.ino) receives display updates over USB serial. To read the illustrated report locally, open `project_website/index.html` in a browser.

## Dashboard and side-view calibration

On the team prototype, join the **AI-Desk-Buddy** Wi-Fi network and open [the local dashboard](http://192.168.4.1:8765/) on a phone or laptop. The dashboard shows live totals, display controls, and session history. The Pi processes video and audio locally and can run without internet access.

With the camera beside the laptop, start side-view calibration. Look at the screen for eight seconds, then down at the desk for eight seconds. When facial landmarks are unreliable, Buddy can compare the current outline with those two references. Repeat calibration after moving the camera. Looking down alone does not establish phone use, and the focus timer cannot measure attention directly.

## Offline voice tests

The original six-command recognizer mapped phrases such as “Begin” and “Let’s start” to **Start**. We sampled 120 phrases per command from [1,632 examples](station/Voice-Examples.txt) and synthesized them with two English voices. The Pi returned the intended command for **720 of 720 clips** across Start, Pause, Status, Clock, Sleep, and Wake.

The [trial results](project_website/assets/voice-trials.csv) cover direct audio input to that version of the recognizer. They do not measure microphone performance, background noise, different human accents, or later game and music commands.

## Vision experiments

The root-level Python scripts, recordings, and trained classifiers document the earlier desktop experiments. In a single-participant evaluation, the schema-3 classifier correctly labeled 75.1% of held-out frames overall. The score describes raw predictions from that experiment. End-to-end accuracy on the deployed station still needs evaluation.

- [Dataset and evaluation](DATASET.md) documents the recordings, session split, and model limitations.
- [Desktop experiment guide](VISION_EXPERIMENTS.md) preserves the original collection, training, live prediction, and early hardware instructions.

## Team 40

| Member | Contributions |
| --- | --- |
| Yexuan He (YH4048) | Data collection design and execution, system design and integration, phone detection, facial feature extraction, OLED interface setup, and debugging across these components. |
| Langyuan Jia (LJ2703) | Phone detection and facial feature debugging, OLED interface refinements, music tempo detection, 3D case design and assembly, and demo video production. |
| Tiduo Weng (TW3184) | System integration and Raspberry Pi deployment, phone detection and posture calibration, offline voice control, Wi-Fi and web dashboard, ESP32 firmware and OLED animations, gesture-based games, and system-wide testing and debugging. |
