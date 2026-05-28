#!/usr/bin/env python3
"""mtRebuild GUI - 端到端图片修复工具"""

import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

from pipeline import run_pipeline


MODELS = [
    "digital-art-4x",
    "upscayl-standard-4x",
    "upscayl-lite-4x",
    "ultrasharp-4x",
    "high-fidelity-4x",
    "remacri-4x",
    "ultramix-balanced-4x",
]

SCALES = [2, 3, 4]
PRESETS = ["默认", "bw", "poster", "photo"]
COLORMODES = {"彩色": "color", "黑白": "bw"}


class App:
    def __init__(self, root):
        self.root = root
        self.root.title("mtRebuild - 图片修复工具")
        self.root.geometry("620x600")
        self.root.resizable(False, False)

        style = ttk.Style()
        style.theme_use("clam")

        self._build_mode_section()
        self._build_input_section()
        self._build_output_section()
        self._build_steps_section()
        self._build_run_section()
        self._build_status_section()

        self._on_upscale_toggled()
        self._on_compress_toggled()
        self._on_vectorize_toggled()

    def _build_mode_section(self):
        frame = ttk.LabelFrame(self.root, text="模式", padding=8)
        frame.pack(fill="x", padx=12, pady=(12, 2))

        self.mode_var = tk.StringVar(value="normal")
        ttk.Radiobutton(frame, text="普通模式（所有图片合并为一个输出）",
                        variable=self.mode_var, value="normal",
                        command=self._on_mode_changed).pack(anchor="w")
        ttk.Radiobutton(frame, text="批量模式（逐个文件处理，分别输出）",
                        variable=self.mode_var, value="batch",
                        command=self._on_mode_changed).pack(anchor="w")

    def _on_mode_changed(self):
        input_path = self.input_var.get().strip()
        if input_path:
            self._auto_output(input_path)

    def _build_input_section(self):
        frame = ttk.LabelFrame(self.root, text="输入", padding=10)
        frame.pack(fill="x", padx=12, pady=(12, 6))

        self.input_var = tk.StringVar()

        ttk.Entry(frame, textvariable=self.input_var).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(frame, text="选择文件", command=self._browse_input_file, width=10).pack(side="left", padx=2)
        ttk.Button(frame, text="选择目录", command=self._browse_input_dir, width=10).pack(side="left", padx=2)

        ttk.Label(frame, text="PDF提取DPI:").pack(side="left", padx=(12, 4))
        self.dpi_var = tk.IntVar(value=300)
        ttk.Spinbox(frame, textvariable=self.dpi_var, from_=72, to=1200, increment=50, width=6).pack(side="left")

    def _build_output_section(self):
        frame = ttk.LabelFrame(self.root, text="输出", padding=10)
        frame.pack(fill="x", padx=12, pady=6)

        self.output_var = tk.StringVar()

        ttk.Entry(frame, textvariable=self.output_var).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(frame, text="选择路径", command=self._browse_output, width=10).pack(side="left")

        fmt_row = ttk.Frame(frame)
        fmt_row.pack(fill="x", pady=(6, 0))
        ttk.Label(fmt_row, text="输出格式:").pack(side="left")
        self.output_fmt_var = tk.StringVar(value="PDF")
        ttk.Radiobutton(fmt_row, text="PDF", variable=self.output_fmt_var,
                        value="PDF", command=self._on_output_fmt_changed).pack(side="left", padx=4)
        ttk.Radiobutton(fmt_row, text="JPG", variable=self.output_fmt_var,
                        value="JPG", command=self._on_output_fmt_changed).pack(side="left", padx=4)
        ttk.Radiobutton(fmt_row, text="CBZ", variable=self.output_fmt_var,
                        value="CBZ", command=self._on_output_fmt_changed).pack(side="left", padx=4)

    def _build_steps_section(self):
        frame = ttk.LabelFrame(self.root, text="处理步骤", padding=10)
        frame.pack(fill="x", padx=12, pady=6)

        # ---- Step 1: Upscale ----
        self.upscale_var = tk.BooleanVar(value=True)
        cb1 = tk.Checkbutton(frame, text="无损放大", variable=self.upscale_var,
                             command=self._on_upscale_toggled)
        cb1.pack(anchor="w")

        up_row = ttk.Frame(frame)
        up_row.pack(fill="x", pady=(2, 4), padx=(24, 0))

        ttk.Label(up_row, text="模型:").pack(side="left")
        self.model_var = tk.StringVar(value=MODELS[0])
        self.model_combo = ttk.Combobox(up_row, textvariable=self.model_var,
                                        values=MODELS, state="readonly", width=22)
        self.model_combo.pack(side="left", padx=(4, 16))

        ttk.Label(up_row, text="倍率:").pack(side="left")
        self.scale_var = tk.IntVar(value=2)
        self.scale_combo = ttk.Combobox(up_row, textvariable=self.scale_var,
                                        values=SCALES, state="readonly", width=4)
        self.scale_combo.pack(side="left", padx=4)

        # ---- Step 2: Compress ----
        self.compress_var = tk.BooleanVar(value=True)
        cb_comp = tk.Checkbutton(frame, text="压缩", variable=self.compress_var,
                                 command=self._on_compress_toggled)
        cb_comp.pack(anchor="w", pady=(6, 0))

        comp_row = ttk.Frame(frame)
        comp_row.pack(fill="x", pady=(2, 4), padx=(24, 0))

        ttk.Label(comp_row, text="格式:").pack(side="left")
        self.compress_fmt_var = tk.StringVar(value="JPEG")
        self.compress_combo = ttk.Combobox(comp_row, textvariable=self.compress_fmt_var,
                                           values=["JPEG", "WebP"],
                                           state="readonly", width=8)
        self.compress_combo.pack(side="left", padx=(4, 12))

        ttk.Label(comp_row, text="质量:").pack(side="left")
        self.compress_q_var = tk.IntVar(value=85)
        self.compress_q_spin = ttk.Spinbox(comp_row, textvariable=self.compress_q_var,
                                           from_=1, to=100, increment=5, width=5)
        self.compress_q_spin.pack(side="left", padx=4)

        # ---- Step 3: Vectorize ----
        self.vectorize_var = tk.BooleanVar(value=True)
        cb2 = tk.Checkbutton(frame, text="矢量化", variable=self.vectorize_var,
                             command=self._on_vectorize_toggled)
        cb2.pack(anchor="w", pady=(6, 0))

        vec_row = ttk.Frame(frame)
        vec_row.pack(fill="x", pady=(2, 4), padx=(24, 0))

        ttk.Label(vec_row, text="色彩:").pack(side="left")
        self.colormode_var = tk.StringVar(value="彩色")
        self.cm_combo = ttk.Combobox(vec_row, textvariable=self.colormode_var,
                                     values=list(COLORMODES.keys()), state="readonly", width=6)
        self.cm_combo.pack(side="left", padx=(4, 16))
        self.cm_combo.bind("<<ComboboxSelected>>", self._on_colormode_changed)

        ttk.Label(vec_row, text="预设:").pack(side="left")
        self.preset_var = tk.StringVar(value="默认")
        self.preset_combo = ttk.Combobox(vec_row, textvariable=self.preset_var,
                                         values=PRESETS, state="readonly", width=8)
        self.preset_combo.pack(side="left", padx=4)

        # Track widgets for toggling
        self._upscale_widgets = [self.model_combo, self.scale_combo]
        self._compress_widgets = [self.compress_combo, self.compress_q_spin]
        self._vectorize_widgets = [self.cm_combo, self.preset_combo]

    def _on_upscale_toggled(self):
        state = "readonly" if self.upscale_var.get() else "disabled"
        for w in self._upscale_widgets:
            w.configure(state=state)

    def _on_compress_toggled(self):
        state = "readonly" if self.compress_var.get() else "disabled"
        for w in self._compress_widgets:
            w.configure(state=state)

    def _on_vectorize_toggled(self):
        state = "readonly" if self.vectorize_var.get() else "disabled"
        for w in self._vectorize_widgets:
            w.configure(state=state)

    def _on_colormode_changed(self, event):
        mode = self.colormode_var.get()
        if mode == "彩色":
            if self.preset_var.get() == "bw":
                self.preset_var.set("默认")
        elif mode == "黑白":
            self.preset_var.set("bw")

    def _build_run_section(self):
        frame = ttk.Frame(self.root)
        frame.pack(fill="x", padx=12, pady=10)

        self.run_btn = ttk.Button(frame, text="开始修复", command=self._start, width=15)
        self.run_btn.pack(side="left")

        self.progress = ttk.Progressbar(frame, mode="determinate", length=280, maximum=100)
        self.progress.pack(side="left", padx=12)

        self.status_label = ttk.Label(frame, text="就绪")
        self.status_label.pack(side="left")

    def _build_status_section(self):
        frame = ttk.LabelFrame(self.root, text="运行日志", padding=6)
        frame.pack(fill="both", expand=True, padx=12, pady=(2, 12))

        self.log = tk.Text(frame, height=8, state="disabled", font=("Consolas", 9),
                           bg="#1e1e1e", fg="#d4d4d4")
        scrollbar = ttk.Scrollbar(frame, command=self.log.yview)
        self.log.configure(yscrollcommand=scrollbar.set)

        self.log.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def _browse_input_file(self):
        path = filedialog.askopenfilename(
            title="选择输入文件",
            filetypes=[("支持的格式", "*.pdf *.cbz *.png *.jpg *.jpeg *.webp"), ("所有文件", "*.*")],
        )
        if path:
            self.input_var.set(path)
            self._auto_output(path)

    def _browse_input_dir(self):
        path = filedialog.askdirectory(title="选择图片目录")
        if path:
            self.input_var.set(path)
            self._auto_output(path)

    def _auto_output(self, input_path):
        p = Path(input_path)
        fmt = self.output_fmt_var.get()
        is_batch = (self.mode_var.get() == "batch")
        if is_batch or p.is_dir():
            out = p.parent / f"{p.name if p.is_dir() else p.stem}_repair"
        elif fmt == "JPG":
            out = p.parent / f"{p.stem}_repair"
        elif fmt == "CBZ":
            out = p.parent / f"{p.stem}_repair.cbz"
        else:
            out = p.parent / f"{p.stem}_repair.pdf"
        self.output_var.set(str(out))

    def _browse_output(self):
        fmt = self.output_fmt_var.get()
        is_batch = (self.mode_var.get() == "batch")
        if is_batch or (self.input_var.get().strip() and Path(self.input_var.get().strip()).is_dir()):
            path = filedialog.askdirectory(title="选择输出目录")
            if path:
                self.output_var.set(path)
        elif fmt == "JPG":
            path = filedialog.askdirectory(title="选择JPG输出目录")
            if path:
                self.output_var.set(path)
        elif fmt == "CBZ":
            path = filedialog.asksaveasfilename(
                title="保存CBZ到",
                defaultextension=".cbz",
                filetypes=[("CBZ漫画文件", "*.cbz")],
            )
            if path:
                self.output_var.set(path)
        else:
            path = filedialog.asksaveasfilename(
                title="保存PDF到",
                defaultextension=".pdf",
                filetypes=[("PDF文件", "*.pdf")],
            )
            if path:
                self.output_var.set(path)

    def _on_output_fmt_changed(self):
        # Update output path when format changes
        input_path = self.input_var.get().strip()
        if input_path:
            self._auto_output(input_path)

    def _log(self, msg):
        self.log.configure(state="normal")
        self.log.insert("end", msg + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _log_threadsafe(self, msg):
        self.root.after(0, self._log, msg)

    def _start(self):
        input_path = self.input_var.get().strip()
        output_path = self.output_var.get().strip()
        if not input_path:
            messagebox.showwarning("提示", "请先选择输入文件或目录。")
            return
        if not output_path:
            messagebox.showwarning("提示", "请指定输出路径。")
            return

        self.run_btn.configure(state="disabled")
        self.progress.configure(mode="determinate", value=0)
        self.status_label.configure(text="运行中...")
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

        colormode = COLORMODES[self.colormode_var.get()]
        preset = None if self.preset_var.get() == "默认" else self.preset_var.get()
        compress_fmt = self.compress_fmt_var.get() if self.compress_var.get() else None
        output_fmt = self.output_fmt_var.get().lower()

        def _progress(val):
            self.root.after(0, lambda: self.progress.configure(value=val))

        def run():
            try:
                result = run_pipeline(
                    input_path,
                    output_path,
                    model=self.model_var.get(),
                    scale=self.scale_var.get(),
                    dpi=self.dpi_var.get(),
                    preset=preset,
                    colormode=colormode,
                    skip_upscale=not self.upscale_var.get(),
                    skip_vectorize=not self.vectorize_var.get() or output_fmt in ("jpg", "cbz"),
                    compress_fmt=compress_fmt,
                    compress_q=self.compress_q_var.get(),
                    output_format=output_fmt,
                    mode=self.mode_var.get(),
                    log=self._log_threadsafe,
                    progress_cb=_progress,
                )

                if result:
                    self.root.after(0, lambda: self._on_done(result))
                else:
                    self.root.after(0, lambda: self._on_error("处理失败：无输出文件"))
            except Exception as e:
                self.root.after(0, lambda: self._on_error(str(e)))

        threading.Thread(target=run, daemon=True).start()

    def _on_done(self, output_path):
        self.progress.configure(value=100)
        self.status_label.configure(text="完成!")
        self.run_btn.configure(state="normal")
        self._log("-" * 40)
        self._log(f"输出文件: {output_path}")
        self._log("处理完成。")
        messagebox.showinfo("完成", f"PDF已生成:\n{output_path}")

    def _on_error(self, msg):
        self.progress.configure(value=0)
        self.status_label.configure(text="失败")
        self.run_btn.configure(state="normal")
        self._log(f"错误: {msg}")
        messagebox.showerror("错误", msg)


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
