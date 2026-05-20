# Python Chess Game

A fully playable Chess Game built entirely in Python using Pygame and Stockfish AI.

This project was created while learning Python over the course of around 2 months. Instead of only following tutorials, I wanted to build something real alongside learning, and since I’ve always had an interest in chess, I decided to challenge myself by creating my own chess game from scratch.

The game includes both a local 2-player mode and an AI opponent powered by the Stockfish chess engine, with multiple difficulty levels ranging from beginner to expert.

---

# Features

##  Gameplay

* Fully playable chess game
* Local 2-player mode on the same computer
* AI opponent with 3 difficulty levels
* Legal move validation
* Check, checkmate, and stalemate detection
* Automatic pawn promotion
* Move history tracking
* Player timers

---

##  User Experience

* Drag-and-drop piece movement
* Click-to-move support
* Smooth piece animations
* Highlighted legal moves
* Last move highlighting
* Sound effects for gameplay actions
* Interactive menu system
* Clean and polished UI

---

# Tech Stack

* Python
* Pygame
* python-chess
* Stockfish Engine

---

# Installation

You can also find the installation instructions at the top of the `chess_game.py` file inside the project.

## 1. Install Required Libraries

```bash id="5v2hqs"
pip install pygame chess stockfish
```

---

## 2. Download the Stockfish Engine

Download Stockfish from:

[Stockfish Official Website](https://stockfishchess.org)

Recommended version:

* AVX2 → best balance of compatibility and performance

---

## 3. Create the Stockfish Folder

Create a folder named:

```bash id="9d3xkm"
stockfish
```

---

## 4. Place the Engine Binary Inside the Folder

### Windows

Place:

```bash id="x7q2na"
stockfish.exe
```

inside:

```bash id="e1k4fz"
stockfish/
```

Final structure:

```bash id="t5v8pu"
stockfish/stockfish.exe
```

### Mac / Linux

Place:

```bash id="q4n2ly"
stockfish
```

inside:

```bash id="g8p3tr"
stockfish/
```

Final structure:

```bash id="n0v6cm"
stockfish/stockfish
```

---

# Run the Game

```bash id="a2m8ws"
python chess_game.py
```

---

# Controls

* Click pieces to move
* Drag and drop supported
* ESC → Return to menu
* R → Restart game

---

# Sound Effects

Sound effects used in this project were sourced from:

[Freesound.org](https://freesound.org)


---

# Author

Hayan Butt
