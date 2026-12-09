# Data Structures and Algorithms 1st Semester Final Project

## Run the fountain monitor

Install uv and use a desktop Python 3.14 installation with Tkinter for the interactive map. From the repository root, run:

```sh
cd "Data Structures and Algorithms"
uv run main.py
```

After opening this project folder, only `uv run main.py` is needed. uv sets up the project environment and installs Pillow using the committed lockfile. The campus map and four fountain photos are included in the `dsa photos` folder.

Choose **Show Water Fountains Map** from either menu, click a red pin, and use **Switch Photo** to see the second view. Close the map window to return to the menu.

To run the automated checks, use `uv run python -m unittest test_monitor`.
