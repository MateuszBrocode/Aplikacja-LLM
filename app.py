import customtkinter as ctk
from tkinter import filedialog, messagebox
import tkinter as tk
from openai import OpenAI
import base64
import threading
import os
import datetime

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:
    from fpdf import FPDF
    FPDF_AVAILABLE = True
except ImportError:
    FPDF_AVAILABLE = False

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class LMStudioApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("LM Studio Chat")
        self.geometry("1300x820")
        self.minsize(1000, 640)

        self.client = None
        self.image_path = None
        self.image_b64 = None
        self.image_mime = None
        self.current_response = ""
        self.current_prompt = ""
        self._img_ref = None  # keep CTkImage reference alive

        self._build_ui()

    # ── UI construction ────────────────────────────────────────────────────

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=3, minsize=340)
        self.grid_columnconfigure(1, weight=7)
        self.grid_rowconfigure(1, weight=1)

        self._build_top_bar()
        self._build_left_panel()
        self._build_right_panel()
        self._build_bottom_bar()

    def _build_top_bar(self):
        bar = ctk.CTkFrame(self, height=60, corner_radius=0)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew")
        bar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(bar, text="LM Studio URL:").grid(row=0, column=0, padx=(15, 5), pady=12)
        self.url_entry = ctk.CTkEntry(bar, width=240)
        self.url_entry.insert(0, "http://localhost:1234")
        self.url_entry.grid(row=0, column=1, padx=5, pady=12, sticky="w")

        ctk.CTkLabel(bar, text="Model:").grid(row=0, column=2, padx=(20, 5), pady=12)
        self.model_entry = ctk.CTkEntry(bar, placeholder_text="(auto-detect)", width=220)
        self.model_entry.grid(row=0, column=3, padx=5, pady=12)

        self.connect_btn = ctk.CTkButton(bar, text="Połącz", width=100, command=self._toggle_connection)
        self.connect_btn.grid(row=0, column=4, padx=10, pady=12)

        self.status_label = ctk.CTkLabel(bar, text="● Rozłączony", text_color="#f87171")
        self.status_label.grid(row=0, column=5, padx=(5, 15), pady=12)

    def _build_left_panel(self):
        left = ctk.CTkScrollableFrame(self, label_text="")
        left.grid(row=1, column=0, sticky="nsew", padx=(10, 5), pady=10)
        left.grid_columnconfigure(0, weight=1)

        # System prompt
        ctk.CTkLabel(left, text="System Prompt", font=ctk.CTkFont(size=13, weight="bold")).grid(
            row=0, column=0, padx=10, pady=(10, 2), sticky="w")
        self.system_prompt = ctk.CTkTextbox(left, height=110, wrap="word")
        self.system_prompt.grid(row=1, column=0, padx=10, pady=(0, 10), sticky="ew")
        self.system_prompt.insert("0.0", "You are a helpful assistant.")

        # Parameters
        params = ctk.CTkFrame(left)
        params.grid(row=2, column=0, padx=10, pady=5, sticky="ew")
        params.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(params, text="Temperatura:").grid(row=0, column=0, padx=10, pady=8, sticky="w")
        self.temp_var = tk.DoubleVar(value=0.7)
        self.temp_value_label = ctk.CTkLabel(params, text="0.70", width=40)
        self.temp_value_label.grid(row=0, column=2, padx=(0, 10))
        ctk.CTkSlider(params, from_=0, to=2, number_of_steps=40,
                      variable=self.temp_var, command=self._on_temp_change).grid(
            row=0, column=1, padx=5, pady=8, sticky="ew")

        ctk.CTkLabel(params, text="Max tokenów:").grid(row=1, column=0, padx=10, pady=8, sticky="w")
        self.max_tokens_entry = ctk.CTkEntry(params, width=80)
        self.max_tokens_entry.insert(0, "1024")
        self.max_tokens_entry.grid(row=1, column=1, padx=5, pady=8, sticky="w")

        # Prompt type
        ctk.CTkLabel(left, text="Typ promptu", font=ctk.CTkFont(size=13, weight="bold")).grid(
            row=3, column=0, padx=10, pady=(14, 4), sticky="w")

        type_frame = ctk.CTkFrame(left)
        type_frame.grid(row=4, column=0, padx=10, pady=2, sticky="ew")
        type_frame.grid_columnconfigure((0, 1), weight=1)
        self.prompt_type = tk.StringVar(value="text")
        ctk.CTkRadioButton(type_frame, text="Tekst", variable=self.prompt_type,
                           value="text", command=self._toggle_prompt_type).grid(
            row=0, column=0, padx=10, pady=10)
        ctk.CTkRadioButton(type_frame, text="Obraz", variable=self.prompt_type,
                           value="image", command=self._toggle_prompt_type).grid(
            row=0, column=1, padx=10, pady=10)

        # User prompt — text mode
        ctk.CTkLabel(left, text="User Prompt", font=ctk.CTkFont(size=13, weight="bold")).grid(
            row=5, column=0, padx=10, pady=(14, 4), sticky="w")

        self.text_prompt_frame = ctk.CTkFrame(left, fg_color="transparent")
        self.text_prompt_frame.grid(row=6, column=0, padx=10, sticky="ew")
        self.text_prompt_frame.grid_columnconfigure(0, weight=1)
        self.user_prompt = ctk.CTkTextbox(self.text_prompt_frame, height=130, wrap="word")
        self.user_prompt.grid(row=0, column=0, sticky="ew")

        # User prompt — image mode
        self.image_prompt_frame = ctk.CTkFrame(left, fg_color="transparent")
        self.image_prompt_frame.grid(row=6, column=0, padx=10, sticky="ew")
        self.image_prompt_frame.grid_columnconfigure(0, weight=1)
        self.image_prompt_frame.grid_remove()

        self.image_preview_label = ctk.CTkLabel(
            self.image_prompt_frame, text="Brak obrazu",
            height=140, fg_color=("gray80", "gray25"), corner_radius=8)
        self.image_preview_label.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        ctk.CTkButton(self.image_prompt_frame, text="Wybierz obraz...",
                      command=self._select_image).grid(row=1, column=0, sticky="ew", pady=(0, 6))

        ctk.CTkLabel(self.image_prompt_frame, text="Pytanie o obraz:").grid(
            row=2, column=0, sticky="w", pady=(4, 2))
        self.image_text_entry = ctk.CTkEntry(
            self.image_prompt_frame, placeholder_text="Opisz ten obraz...")
        self.image_text_entry.grid(row=3, column=0, sticky="ew")

        # Buttons
        self.send_btn = ctk.CTkButton(
            left, text="Wyślij  ▶", height=42,
            font=ctk.CTkFont(size=14, weight="bold"), command=self._send)
        self.send_btn.grid(row=7, column=0, padx=10, pady=(16, 4), sticky="ew")

        ctk.CTkButton(left, text="Wyczyść", height=34, fg_color="transparent",
                      border_width=1, command=self._clear).grid(
            row=8, column=0, padx=10, pady=(0, 14), sticky="ew")

    def _build_right_panel(self):
        right = ctk.CTkFrame(self)
        right.grid(row=1, column=1, sticky="nsew", padx=(5, 10), pady=10)
        right.grid_rowconfigure(2, weight=1)
        right.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(right, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 0))
        ctk.CTkLabel(header, text="Odpowiedź modelu",
                     font=ctk.CTkFont(size=13, weight="bold")).pack(side="left")
        self.copy_btn = ctk.CTkButton(header, text="Kopiuj", width=70, height=26,
                                      command=self._copy_response)
        self.copy_btn.pack(side="right")

        # Prompt preview (collapsible)
        self.show_prompt_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(right, text="Pokaż prompt w panelu",
                        variable=self.show_prompt_var,
                        command=self._toggle_prompt_preview).grid(
            row=1, column=0, padx=14, pady=4, sticky="w")

        self.prompt_preview_box = ctk.CTkTextbox(right, height=80, wrap="word",
                                                 fg_color=("gray88", "gray20"))
        self.prompt_preview_box.grid(row=1, column=0, padx=10, pady=(28, 0), sticky="ew")
        self.prompt_preview_box.configure(state="disabled")
        self.prompt_preview_box.grid_remove()

        self.response_box = ctk.CTkTextbox(right, font=ctk.CTkFont(family="Courier", size=12),
                                           wrap="word")
        self.response_box.grid(row=2, column=0, padx=10, pady=(6, 10), sticky="nsew")
        self.response_box.configure(state="disabled")

    def _build_bottom_bar(self):
        bar = ctk.CTkFrame(self, height=64, corner_radius=0)
        bar.grid(row=2, column=0, columnspan=2, sticky="ew")

        ctk.CTkLabel(bar, text="Zapisz:", font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=0, column=0, padx=(15, 8), pady=16)

        self.include_prompt_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(bar, text="Z promptem", variable=self.include_prompt_var).grid(
            row=0, column=1, padx=8, pady=16)

        ctk.CTkLabel(bar, text="Format:").grid(row=0, column=2, padx=(24, 6), pady=16)

        self.save_format = tk.StringVar(value="txt")
        ctk.CTkRadioButton(bar, text="TXT", variable=self.save_format, value="txt").grid(
            row=0, column=3, padx=6, pady=16)
        ctk.CTkRadioButton(bar, text="PDF", variable=self.save_format, value="pdf").grid(
            row=0, column=4, padx=6, pady=16)

        ctk.CTkButton(bar, text="Zapisz plik...", width=130, command=self._save_file).grid(
            row=0, column=5, padx=20, pady=16)

    # ── Callbacks ─────────────────────────────────────────────────────────

    def _on_temp_change(self, val):
        self.temp_value_label.configure(text=f"{float(val):.2f}")

    def _toggle_prompt_type(self):
        if self.prompt_type.get() == "text":
            self.image_prompt_frame.grid_remove()
            self.text_prompt_frame.grid()
        else:
            self.text_prompt_frame.grid_remove()
            self.image_prompt_frame.grid()

    def _toggle_prompt_preview(self):
        if self.show_prompt_var.get():
            self.prompt_preview_box.grid()
        else:
            self.prompt_preview_box.grid_remove()

    def _select_image(self):
        if not PIL_AVAILABLE:
            messagebox.showerror("Brak biblioteki", "Zainstaluj Pillow: pip install Pillow")
            return
        path = filedialog.askopenfilename(
            title="Wybierz obraz",
            filetypes=[("Obrazy", "*.png *.jpg *.jpeg *.gif *.webp"), ("Wszystkie", "*.*")])
        if not path:
            return
        self.image_path = path
        ext = os.path.splitext(path)[1].lower().lstrip(".")
        self.image_mime = f"image/{'jpeg' if ext == 'jpg' else ext}"
        with open(path, "rb") as f:
            self.image_b64 = base64.b64encode(f.read()).decode("utf-8")

        img = Image.open(path)
        img.thumbnail((280, 140))
        ctk_img = ctk.CTkImage(light_image=img, size=img.size)
        self._img_ref = ctk_img
        self.image_preview_label.configure(image=ctk_img, text="")

    def _toggle_connection(self):
        if self.client is None:
            self._connect()
        else:
            self._disconnect()

    def _connect(self):
        url = self.url_entry.get().strip().rstrip("/")
        try:
            self.client = OpenAI(base_url=f"{url}/v1", api_key="lm-studio")
            models = self.client.models.list()
            if models.data and not self.model_entry.get().strip():
                self.model_entry.delete(0, "end")
                self.model_entry.insert(0, models.data[0].id)
            self.status_label.configure(text="● Połączono", text_color="#4ade80")
            self.connect_btn.configure(text="Rozłącz", fg_color="#6b7280",
                                       hover_color="#4b5563")
        except Exception as e:
            self.client = None
            messagebox.showerror("Błąd połączenia", str(e))

    def _disconnect(self):
        self.client = None
        self.status_label.configure(text="● Rozłączony", text_color="#f87171")
        self.connect_btn.configure(text="Połącz", fg_color=("#3b8ed0", "#1f6aa5"),
                                   hover_color=("#36719f", "#144870"))

    def _build_messages(self):
        messages = []
        sys_text = self.system_prompt.get("0.0", "end").strip()
        if sys_text:
            messages.append({"role": "system", "content": sys_text})

        if self.prompt_type.get() == "text":
            user_text = self.user_prompt.get("0.0", "end").strip()
            if not user_text:
                raise ValueError("Wpisz User Prompt przed wysłaniem.")
            messages.append({"role": "user", "content": user_text})
            self.current_prompt = user_text
        else:
            if not self.image_b64:
                raise ValueError("Wybierz obraz przed wysłaniem.")
            question = self.image_text_entry.get().strip() or "Opisz ten obraz."
            messages.append({
                "role": "user",
                "content": [
                    {"type": "text", "text": question},
                    {"type": "image_url",
                     "image_url": {"url": f"data:{self.image_mime};base64,{self.image_b64}"}}
                ]
            })
            self.current_prompt = f"[Obraz: {os.path.basename(self.image_path)}]\n{question}"

        return messages

    def _send(self):
        if not self.client:
            messagebox.showwarning("Brak połączenia", "Najpierw połącz się z LM Studio.")
            return

        try:
            messages = self._build_messages()
        except ValueError as e:
            messagebox.showwarning("Brak danych", str(e))
            return

        model = self.model_entry.get().strip() or "local-model"
        try:
            max_tok = int(self.max_tokens_entry.get())
        except ValueError:
            max_tok = 1024

        # Update prompt preview
        self.prompt_preview_box.configure(state="normal")
        self.prompt_preview_box.delete("0.0", "end")
        self.prompt_preview_box.insert("0.0", self.current_prompt)
        self.prompt_preview_box.configure(state="disabled")

        # Clear response
        self.response_box.configure(state="normal")
        self.response_box.delete("0.0", "end")
        self.response_box.configure(state="disabled")
        self.current_response = ""
        self.send_btn.configure(state="disabled", text="Generowanie…")

        def run():
            try:
                stream = self.client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=self.temp_var.get(),
                    max_tokens=max_tok,
                    stream=True,
                )
                for chunk in stream:
                    delta = chunk.choices[0].delta.content or ""
                    if delta:
                        self.current_response += delta
                        self.after(0, self._append_chunk, delta)
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Błąd API", str(e)))
            finally:
                self.after(0, self._generation_done)

        threading.Thread(target=run, daemon=True).start()

    def _append_chunk(self, text):
        self.response_box.configure(state="normal")
        self.response_box.insert("end", text)
        self.response_box.see("end")
        self.response_box.configure(state="disabled")

    def _generation_done(self):
        self.send_btn.configure(state="normal", text="Wyślij  ▶")

    def _clear(self):
        self.user_prompt.delete("0.0", "end")
        self.response_box.configure(state="normal")
        self.response_box.delete("0.0", "end")
        self.response_box.configure(state="disabled")
        self.prompt_preview_box.configure(state="normal")
        self.prompt_preview_box.delete("0.0", "end")
        self.prompt_preview_box.configure(state="disabled")
        self.current_response = ""
        self.current_prompt = ""

    def _copy_response(self):
        if self.current_response:
            self.clipboard_clear()
            self.clipboard_append(self.current_response)
            self.copy_btn.configure(text="Skopiowano!")
            self.after(1500, lambda: self.copy_btn.configure(text="Kopiuj"))

    # ── File save ─────────────────────────────────────────────────────────

    def _save_file(self):
        if not self.current_response:
            messagebox.showwarning("Brak treści", "Nie ma nic do zapisania.")
            return

        fmt = self.save_format.get()
        default_name = f"odpowiedz_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"

        if fmt == "txt":
            filetypes = [("Plik tekstowy", "*.txt"), ("Wszystkie", "*.*")]
            ext = ".txt"
        else:
            filetypes = [("Plik PDF", "*.pdf"), ("Wszystkie", "*.*")]
            ext = ".pdf"

        path = filedialog.asksaveasfilename(
            title="Zapisz jako",
            defaultextension=ext,
            filetypes=filetypes,
            initialfile=default_name,
        )
        if not path:
            return

        include_prompt = self.include_prompt_var.get()
        content = ""
        if include_prompt and self.current_prompt:
            content += f"=== PROMPT ===\n{self.current_prompt}\n\n=== ODPOWIEDŹ ===\n"
        content += self.current_response

        try:
            if fmt == "txt":
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)
            else:
                self._write_pdf(path, content)
            messagebox.showinfo("Zapisano", f"Plik zapisany:\n{path}")
        except Exception as e:
            messagebox.showerror("Błąd zapisu", str(e))

    def _write_pdf(self, path, content):
        if not FPDF_AVAILABLE:
            messagebox.showerror("Brak biblioteki",
                                 "Zainstaluj fpdf2: pip install fpdf2")
            return

        import re
        # Remove emoji and symbols unsupported by standard PDF fonts
        emoji_pattern = re.compile(
            "[\U0001F300-\U0001F9FF"
            "\U00002702-\U000027B0"
            "\U000024C2-\U0001F251"
            "\U0001FA00-\U0001FA6F"
            "\U0001FA70-\U0001FAFF"
            "\U00002500-\U00002BEF]+",
            flags=re.UNICODE)
        content = emoji_pattern.sub("", content)

        pdf = FPDF()
        pdf.add_page()
        pdf.set_margins(15, 15, 15)
        pdf.set_auto_page_break(auto=True, margin=15)

        app_dir = os.path.dirname(os.path.abspath(__file__))
        font_path = os.path.join(app_dir, "DejaVuSans.ttf")
        if os.path.exists(font_path):
            pdf.add_font("DejaVu", fname=font_path)
            pdf.set_font("DejaVu", size=11)
        else:
            messagebox.showerror("Brak czcionki",
                                 f"Nie znaleziono DejaVuSans.ttf w:\n{app_dir}\n\n"
                                 "Pobierz plik i umieść obok app.py.")
            return

        for line in content.split("\n"):
            pdf.multi_cell(0, 7, txt=line if line else " ")

        pdf.output(path)


if __name__ == "__main__":
    app = LMStudioApp()
    app.mainloop()
