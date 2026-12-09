from fountain_locations import locations
import tkinter as tk
from tkinter import messagebox
from pathlib import Path
from PIL import Image, ImageOps, ImageTk

photo_folder = Path(__file__).parent / "dsa photos"
map_file = "main_map.jpeg"

photo_files = {
    "F-0001": ["fountain_1_mb_1.jpg", "fountain_1_mb_2.jpg"],
    "F-0002": ["fountain_2_mph_1.jpg", "fountain_2_mph_2.jpg"],
}

# loads a picture/image at an appropriate size that fits the window
def load_picture(filename, max_size):
    with Image.open(photo_folder / filename) as original:
        image = ImageOps.exif_transpose(original)
        image.thumbnail(max_size)
        return ImageTk.PhotoImage(image)

# Lets the program open phots and switch between them
def show_fountain_photos(parent, fountain_id):
    filenames = photo_files[fountain_id]

    viewer = tk.Toplevel(parent)
    viewer.title(fountain_id)
    tk.Label(viewer, text=locations[fountain_id]).pack(pady=5)

    picture = tk.Label(viewer)
    picture.pack()
    counter = tk.Label(viewer)
    counter.pack()

    def display(index):
        try:
            photo = load_picture(filenames[index], (500, 400))
        except OSError as error:
            messagebox.showerror("Cannot open photo", str(error), parent=viewer)
            return
        picture.configure(image=photo)
        picture.image = photo # Keeps the displayed photo in memory
        counter.configure(text=f"Photo {index+1} of 2")
        switch.configure(command=lambda: display(1 - index))

    switch = tk.Button(viewer, text="Switch Photo")
    switch.pack(pady=5)
    display(0)

# Makes the two red pins interactable
def show_water_fountains_map():
    try:
        window = tk.Tk()
    except tk.TclError as error:
        raise OSError("A desktop display is needed to open the map.") from error
    window.title("Show Water Fountains Map")
    tk.Label(window, text="Click a red pin to see the fountain photos.").pack()

    try:
        campus_map = load_picture(map_file, (800, 500))
    except OSError:
        window.destroy()
        raise
    width = campus_map.width()
    height = campus_map.height()

    canvas = tk.Canvas(window, width=width, height=height,
                       highlightthickness=0)
    canvas.pack()
    canvas.create_image(0, 0, anchor="nw", image=campus_map)

    def click_map(event):
        # Convert the click to coordinates on the original 1280 × 853 map.
        x = event.x * 1280 / width
        y = event.y * 853 / height

        if 325 <= x <= 380 and 273 <= y <= 345:
            show_fountain_photos(window, "F-0001")
        elif 512 <= x <= 568 and 170 <= y <= 240:
            show_fountain_photos(window, "F-0002")

    canvas.bind("<Button-1>", click_map)
    window.mainloop()


if __name__ == "__main__":
    show_water_fountains_map()

