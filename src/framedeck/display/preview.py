class Preview:
    def __init__(self, stop):
        import tkinter as tk
        from PIL import ImageTk

        self.root = tk.Tk()
        self.root.title("FrameDeck")
        self.root.protocol("WM_DELETE_WINDOW", stop)
        self.root.bind("<Escape>", lambda e: stop())
        self.label = tk.Label(self.root, borderwidth=0)
        self.label.pack()
        self.photo = ImageTk.PhotoImage

    def show(self, image):
        self.image = self.photo(image)
        self.label.configure(image=self.image)

    def close(self):
        self.root.destroy()
