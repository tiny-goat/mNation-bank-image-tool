import sys
import struct
import os
import ctypes
import random
import json
 
def get_resource_path(relative_path):
        
        if hasattr(sys, "frozen"):
            base_path = os.path.dirname(sys.executable)
        else:
            base_path = os.path.dirname(__file__)
            
        return os.path.join(base_path, relative_path)
        
from PyQt5.QtWidgets import (QApplication, QMainWindow, QPushButton, QVBoxLayout, 
                             QLabel, QFileDialog, QMessageBox, QProgressBar, QHBoxLayout, 
                             QWidget, QScrollArea, QFrame, QCheckBox, QSplashScreen )
from PyQt5.QtGui import QPixmap, QImage, QIcon, QColor, QPainter, QFont
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QSize, QTimer, QRect
from PIL import Image

# splash messages here
SPLASH_MESSAGES = [
    "Heads Up: Use .PNG files with the lowest\ncompression level you can export!",
    "Heads Up: Please use .PNG files with a low bit-depth (less than 8)\nor click on 'Enable FS Dither' checkbox.",
    "Heads Up: Have a Stock .BIN or .BNK! Pull one from your unit,\nand place it in an easy-to-find folder!",
    "Heads Up: Do you have the correct files by now?\nYou should probably check if you do, just to be safe.",
    "Heads Up: Make sure your Source and\nTarget Volume is the same!",
    "Heads Up: If you see garbled images when you open a .BNK file,\n please ignore them!",
    "Heads Up: You can actually click on this text to\n cycle to another one, yup.",
    "This software is not for sale. If you paid for this software, you have been scammed and must\n demand your money back immediately.",
    "Welcome!",
]

class InjectionWorker(QThread):
    progress = pyqtSignal(int)
    finished = pyqtSignal(bytearray) # return modified buffer
    error = pyqtSignal(str)

    def __init__(self, bnk_data, png_path, pal_path, index, dither_enabled):
        super().__init__()
        # pass data buffer itself to modify it in memory
        self.bnk_data = bytearray(bnk_data)
        self.png_path, self.pal_path, self.index = png_path, pal_path, index
        
        self.dither_enabled = dither_enabled

    def run(self):
        try:
            # step1, get palette
            palette = [0] * 768
            with open(self.pal_path, 'r') as f:
                for line in f:
                    parts = line.split()
                    if len(parts) >= 2:
                        idx = int(parts[0], 16)
                        rgb_vals = [int(x) for x in parts[1].split(',')[:3]]
                        palette[idx*3 : idx*3+3] = rgb_vals

            # step2, replacement png processing
            img = Image.open(self.png_path).convert('RGBA')
            img_w, img_h = img.size
            rgb_data = img.convert('RGB')
            
            # special system index colors, some of the colors may become transparent when they shouldn't be,
            # so this is a way to prevent that from happening
            protected_palette = list(palette)
            for poisonous_idx in [0, 1, 2, 7]:
                protected_palette[poisonous_idx*3 : poisonous_idx*3+3] = [255, 0, 255]

            pal_img = Image.new('P', (1, 1))
            pal_img.putpalette(protected_palette) 

            # quantization process done usually in the SDYD/TJ40
            self.progress.emit(20)
            
            # optional fs dither tickbox (if user REALLY wants smooth graphics)
            if self.dither_enabled:
                mode = Image.Dither.FLOYDSTEINBERG
            else:
                mode= Image.Dither.NONE
                
            quantized = rgb_data.quantize(palette=pal_img, dither=mode)
            raw_quantized = list(quantized.getdata())           
            self.progress.emit(60)

            final_data = []
            for i in range(len(raw_quantized)):
                src_r, src_g, src_b, src_a = img.getpixel((i % img_w, i // img_w))
                
                if src_a < 128:
                    final_data.append(0x00) # find out that 00 is always transparent
                elif src_r > 250 and src_g > 250 and src_b > 250:
                    final_data.append(0xAF) # clip all solid whites to known white (0xAF) to prevent color mismatch on actual hardware output
                else:
                    val = raw_quantized[i]
                    if val in [0, 1, 2, 7]:
                        brightness = (src_r + src_g + src_b) / 3
                        final_data.append(0x08 if brightness < 128 else 0xAF) # 0x08 is a known value to black, and 0xAF is pure white
                    else:
                        final_data.append(val)

            self.progress.emit(80)

            # step3, buffer injection
            offset = 0
            count = 0
            success = False
            file_size = len(self.bnk_data)

            while offset < file_size - 4:
                w, h = struct.unpack('<HH', self.bnk_data[offset:offset+4])
                if 8 <= w <= 720 and 8 <= h <= 480 and w % 2 == 0:
                    expected_pixels = w * h
                    if offset + 4 + expected_pixels <= file_size:
                        sample_size = min(64, expected_pixels)
                        sample = self.bnk_data[offset + 4 : offset + 4 + sample_size]
                        if len(set(sample)) <= 16:  
                            count += 1
                            if count == self.index:
                                if w != img_w or h != img_h:
                                    self.error.emit(f"Size Mismatch!\nBank: {w}x{h}\nPNG: {img_w}x{img_h}")
                                    return
                                # apply the clean data
                                self.bnk_data[offset+4 : offset+4+expected_pixels] = bytes(final_data)
                                success = True
                                break
                            offset += 4 + expected_pixels
                            continue
                offset += 2

            if success:
                self.progress.emit(100)
                self.finished.emit(self.bnk_data)
            else:
                self.error.emit(f"Target #{self.index} could not be located.")

        except Exception as e:
            self.error.emit(f"Worker Error: {str(e)}")

class InjectorWorkbench(QMainWindow):
    def __init__(self):
        super().__init__()
        self.apply_fusion()

    # configs, files n stuff
        base_path = os.path.dirname(os.path.abspath(sys.argv[0]))
        self.config_path = os.path.join(base_path, "setting.json")
    
        settings = self.load_config()
    
        self.last_bank_dir = settings.get("prev_bnk_dir", "")
        self.last_png_dir = settings.get("prev_png_dir", "")
        self.last_bin_dir = settings.get("prev_bin_dir", "")
        
        self.setWindowTitle("tiny's mNation BNK Image Tool")
        self.setGeometry(480,300,1000,400)
        
        self.target_index = None
        self.bnk_path = ""
        self.png_path = ""
        self.current_bnk_data = None
        
    # palette file goes here, in the future i may make the option of switchable palletes, if different ones exist, that is.
        self.palette_path = get_resource_path("palette_refresh.txt")
        icon_path = get_resource_path("icon.png")
        
        self.setWindowIcon(QIcon(icon_path))
        self.init_ui()
        
        self.dither_check.setChecked(settings.get("dither_enabled", False))
        
    # configs n stuff 2        
    def load_config(self):
        defaults = {
            "prev_bnk_dir": "",
            "prev_png_dir": "",
            "prev_bin_dir": "",
            "dither_enabled": False
        }
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r') as f:
                    return {**defaults, **json.load(f)}
            except:
                return defaults
        return defaults
        
    def save_config(self):
        config = {
            "prev_bnk_dir": os.path.normpath(self.last_bank_dir) if self.last_bank_dir else "",
            "prev_png_dir": os.path.normpath(self.last_png_dir) if self.last_png_dir else "",
            "prev_bin_dir": os.path.normpath(self.last_bin_dir) if self.last_bin_dir else "",
            "dither_enabled": self.dither_check.isChecked()
        }
        with open(self.config_path, 'w') as f:
            json.dump(config, f, indent=4)

    # these are just for aesthetics
    def apply_fusion(self):
            self.setStyleSheet("""
                QMainWindow {
                    background-color: #FFFFFF;
                }
                QWidget {
                    background-color: #000000;
                    color: #FFFFFF;
                    font-family: 'Arial', sans-serif;
                    font-size: 15px;
                }
                QLabel {
                    font-weight: bold;
                    font-size: 14px;
                    color: #FFFFFF;
                }
                QScrollArea {
                    border: 2px solid #222222;
                    background-color: #FEFEFE;
                }
                QPushButton {
                    background-color: #44444F;
                    color: #FFFFFF;
                    border: none;
                    border-radius: 1px;
                    padding: 6px;
                    font-weight: bold;
                    text-align: center;
                }
                QPushButton:hover {
                    background-color: #1077CF;
                }
                QPushButton:pressed {
                    background-color: #44449F;
                }
                QPushButton#extract_btn {
                    background-color: #222222;
                    font-size: 11px;
                }
                QPushButton#extract_btn:hover {
                    background-color: #333333;
                }
                QProgressBar {
                    border: 1px solid #333;
                    background: #111;
                    text-align: center;
                    border-radius: 1px;
                }
                QProgressBar::chunk {
                    background-color: #229933;
                }
            """)
            
    def init_ui(self):
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        outer_layout = QHBoxLayout(main_widget)

        # SRC Prev
        left_panel = QVBoxLayout()
        self.original_preview = QLabel("Select asset from the bank\nto preview it here")
        self.original_preview.setAlignment(Qt.AlignCenter)
        self.original_preview.setStyleSheet("background: #222; border: 2px solid #444; color: white;")
        self.original_preview.setFixedSize(250, 250)
        left_panel.addWidget(self.original_preview)
        left_panel.addWidget(QLabel("<b>SRC PREV INFO</b>"))
        self.slot_info_label = QLabel("")
        self.slot_info_label.setStyleSheet("color: #0E2; font-size: 15px; font-weight: normal;")
        left_panel.addWidget(self.slot_info_label)
        left_panel.addStretch()
        outer_layout.addLayout(left_panel, 1)

        # Asset bank
        center_panel = QVBoxLayout()
        center_panel.addWidget(QLabel("<b>Asset Bank</b>"), alignment=Qt.AlignCenter)

        self.scroll = QScrollArea()
        self.scroll_content = QWidget()
        self.bank_list_layout = QVBoxLayout(self.scroll_content)
        self.scroll.setWidget(self.scroll_content)
        self.scroll.setWidgetResizable(True)
        center_panel.addWidget(self.scroll)
        outer_layout.addLayout(center_panel, 2)
        
        
        btn_load = QPushButton("Open .BNK / .BIN")
        btn_load.setStyleSheet("height: 35px; font-weight: bold;")
        btn_load.clicked.connect(self.load_bank)
        center_panel.addWidget(btn_load)

        # Replace image
        right_panel = QVBoxLayout()

        self.preview_label = QLabel("No Image Selected!")
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setStyleSheet("background: #222; border: 2px solid #444; color: white;")
        self.preview_label.setFixedSize(250, 250)
        right_panel.addWidget(self.preview_label)
        
        self.btn_png = QPushButton("Select Replacement (PNG)")
        self.btn_png.clicked.connect(self.load_png)
        right_panel.addWidget(self.btn_png)
        
        self.btn_bin = QPushButton("Replace with... (BIN)")
        self.btn_bin.clicked.connect(self.load_bin_replacement)
        right_panel.addWidget(self.btn_bin)

        self.status_label = QLabel("no file opened yet...")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet("color: white; font-weight: bold; font-size: 12px;")
        right_panel.addWidget(self.status_label)

        self.bar = QProgressBar()
        right_panel.addWidget(self.bar)
        
        self.dither_check = QCheckBox("Enable FS-Dither")
        self.dither_check.setStyleSheet("color: white; font-weight: bold; font-size: 12px;")
        self.dither_check.setChecked(False)

        right_panel.addWidget(self.dither_check)
        
        self.inject_btn = QPushButton("Inject")
        self.inject_btn.setEnabled(False)
        self.inject_btn.setStyleSheet("background-color: #1077CF; color: white; border-radius: 2px; font-weight: bold; height: 35px;")
        self.inject_btn.clicked.connect(self.run_injection)
        right_panel.addWidget(self.inject_btn)

        self.save_btn = QPushButton("<<SAVE FILE>>")
        self.save_btn.setEnabled(False)
        self.save_btn.setStyleSheet("background-color: #159C15; color: white; border-radius: 2px; font-weight: bold; height: 40px;")
        self.save_btn.clicked.connect(self.save_bnk)
        right_panel.addWidget(self.save_btn)
        right_panel.addStretch()
        outer_layout.addLayout(right_panel, 1)
        
        self.reload_splash_btn = QPushButton(random.choice(SPLASH_MESSAGES))
        self.reload_splash_btn.setStyleSheet("background: #000; color: white;")
        self.reload_splash_btn.clicked.connect(self.reload_splash_message)
        center_panel.addWidget(self.reload_splash_btn)
        
    def reload_splash_message(self):
        new_text = random.choice(SPLASH_MESSAGES)
        self.reload_splash_btn.setText(new_text)

    def load_bank(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open File", self.last_bank_dir, "mNation Bank or Ready file (*.bnk *.bin)")
        if not path: return

        self.last_bank_dir = os.path.dirname(path)
        self.save_config()
        self.bnk_path = path
        
        try:
            with open(path, 'rb') as f:
                self.current_bnk_data = bytearray(f.read())
            
            # reset ui list
            while self.bank_list_layout.count():
                item = self.bank_list_layout.takeAt(0)
                if item.widget(): item.widget().deleteLater()

            pal = self.get_pal_list()
            offset = 0
            img_count = 0
            
            while offset < len(self.current_bnk_data) - 4:
                w, h = struct.unpack('<HH', self.current_bnk_data[offset:offset+4])
                if 8 <= w <= 720 and 8 <= h <= 480 and w % 2 == 0:
                    expected_pixels = w * h
                    if offset + 4 + expected_pixels <= len(self.current_bnk_data):
                        sample = self.current_bnk_data[offset + 4 : offset + 4 + min(64, expected_pixels)]
                        if len(set(sample)) <= 16:
                            img_count += 1
                            pixel_data = self.current_bnk_data[offset + 4 : offset + 4 + expected_pixels]
                            
                            hex_offset = f"0x{offset:08X}"
                            
                            qimg = self.render_to_qimage(pixel_data, w, h, pal)
                            self.add_to_list(qimg, w, h, img_count, pixel_data, hex_offset)
                            offset += 4 + expected_pixels
                            continue
                offset += 2

            self.status_label.setText(f"Loaded: {os.path.basename(path)}\nFound {img_count} assets.")
            self.save_btn.setEnabled(True)

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Load fail: {str(e)}")

    def render_to_qimage(self, pixel_data, w, h, pal):
        img = Image.frombytes('P', (w, h), pixel_data)
        img.putpalette(pal)
        rgba = img.convert("RGBA")
        raw = list(rgba.getdata())
        # We already know that 0x00 is always transparent... soooo
        clean = [(0,0,0,0) if pixel_data[i] == 0 else raw[i] for i in range(len(pixel_data))]
        rgba.putdata(clean)
        return QImage(rgba.tobytes(), w, h, QImage.Format_RGBA8888)

    def add_to_list(self, qimg, w, h, idx, raw_bytes, hex_offset):
        container = QWidget()
        row_layout = QHBoxLayout(container)
        
        # the things
        btn_text = f"  Image {idx}"
        btn = QPushButton(btn_text)
        btn.setIcon(QIcon(QPixmap.fromImage(qimg)))
        btn.setIconSize(QSize(90, 90))
        btn.setStyleSheet("text-align: center; padding: 5px; font-size: 12px;")
        
        btn.clicked.connect(lambda checked, i=idx, width=w, height=h, img=qimg, off=hex_offset: 
                            self.select_slot(i, width, height, img, off))
        
        row_layout.addWidget(btn, 4)

        # buttons for dumping the data to usable format, in this case .PNG and .BIN (mostly use for analysis, or raw transfer to other .BNK)
        extract_col = QVBoxLayout()
        btn_bin = QPushButton("raw .BIN")
        btn_bin.clicked.connect(lambda checked, i=idx, width=w, height=h, rb=raw_bytes: 
                                self.extract_slot(i, width, height, rb, mode='bin'))
        
        btn_png = QPushButton("get .PNG")
        btn_png.clicked.connect(lambda checked, i=idx, width=w, height=h, rb=raw_bytes: 
                                self.extract_slot(i, width, height, rb, mode='png'))
        
        extract_col.addWidget(btn_bin)
        extract_col.addWidget(btn_png)
        row_layout.addLayout(extract_col, 1)
        
        btn_bin.setObjectName("extract_btn")
        btn_png.setObjectName("extract_btn")

        self.bank_list_layout.addWidget(container)
        
    def extract_slot(self, idx, w, h, raw_bytes, mode='png'):
        # initial filenames... might change these soon
        default_name = f"img_{idx}_{w}x{h}.{mode}"
        path, _ = QFileDialog.getSaveFileName(self, f"Extract to {mode.upper()}", default_name, f"Files (*.{mode})")
        
        if not path: return

        try:
            if mode == 'bin':
                # write raw pixel indices (with 4-byte header)
                with open(path, 'wb') as f:
                    header = struct.pack('<HH', w, h)
                    f.write(header + raw_bytes)
            else:
                # convert raw indices to PNG using the palette
                pal = self.get_pal_list()
                img = Image.frombytes('P', (w, h), raw_bytes)
                img.putpalette(pal)
                
                # apply the transparency system used in the preview
                rgba = img.convert("RGBA")
                raw_rgba = list(rgba.getdata())
                clean = [(0,0,0,0) if raw_bytes[i] == 0 else raw_rgba[i] for i in range(len(raw_bytes))]
                rgba.putdata(clean)
                rgba.save(path)

            QMessageBox.information(self, "Success!", f"Extracted to:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Extract Error", str(e))

    def select_slot(self, idx, w, h, qimg, hex_offset):
        self.target_index = idx
        # for validating the size
        self.target_w = w
        self.target_h = h
        
        # update left panel
        pix = QPixmap.fromImage(qimg)
        self.original_preview.setPixmap(pix.scaled(250, 250, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        
        # preview details
        self.slot_info_label.setText(f"Image Size: {w}x{h}\nHex Location: {hex_offset}")
        
        self.status_label.setText(f"Selected: Image {idx}\nSize Required: {w}x{h}")
        self.check_ready()

    def load_png(self):
        if self.target_index is None:
            QMessageBox.warning(self, "Select Required!", "Select an image in the Asset Bank first.")
            return
            
        path, _ = QFileDialog.getOpenFileName(self, "Open PNG", self.last_png_dir, "Images (*.png)")
        if path:
            self.last_png_dir = os.path.dirname(path)
            self.save_config()
            self.png_path = path
            pix = QPixmap(path)
            self.preview_label.setPixmap(pix.scaled(300, 300, Qt.KeepAspectRatio))
            self.check_ready()
            
    def load_bin_replacement(self):
        if self.target_index is None:
            QMessageBox.warning(self, "Select Required!", "Select an image in the Asset Bank first.")
            return

        path, _ = QFileDialog.getOpenFileName(self, "Open BIN Replacement", self.last_bin_dir, "Binary Files (*.bin)")
        if not path: return
        
        self.last_bin_dir = os.path.dirname(path)
        self.save_config()

        try:
            with open(path, 'rb') as f:
                new_data = f.read()

            # header check (4 bytes: w + h)
            header_w, header_h = struct.unpack('<HH', new_data[:4])
            actual_pixel_data = new_data[4:]

            # file size must match target slot
            if header_w != self.target_w or header_h != self.target_h:
                QMessageBox.critical(self, "Oops! Size Mismatch", 
                    f"BIN Header: {header_w}x{header_h}\n"
                    f"Target: {self.target_w}x{self.target_h}")
                return

            # reuse preview system
            pal = self.get_pal_list()
            qimg = self.render_to_qimage(actual_pixel_data, header_w, header_h, pal)
            
            pix = QPixmap.fromImage(qimg)
            self.preview_label.setPixmap(pix.scaled(250, 250, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            
            # data for inject
            self.pending_bin_data = actual_pixel_data
            self.status_label.setText(f"BIN Ready: {os.path.basename(path)}")
            self.inject_btn.setEnabled(True)
            self.png_path = "" # remove png path for bin mode awareness

        except Exception as e:
            QMessageBox.critical(self, "Oops...", f"Can't load BIN: {str(e)}")

    def check_ready(self):
        if self.target_index and self.png_path:
            self.inject_btn.setEnabled(True)

    def get_pal_list(self):
        pal = [0] * 768
        try:
            with open(self.palette_path, 'r') as f:
                for line in f:
                    p = line.split()
                    if len(p) >= 2:
                        idx = int(p[0], 16)
                        rgb = [int(x) for x in p[1].split(',')[:3]]
                        pal[idx*3:idx*3+3] = rgb
        except: pass
        return pal

    def run_injection(self):
        # mode 1 - bin
        if hasattr(self, 'pending_bin_data') and self.pending_bin_data:
            self.bar.setValue(50)
            offset = 0
            count = 0
            while offset < len(self.current_bnk_data) - 4:
                w, h = struct.unpack('<HH', self.current_bnk_data[offset:offset+4])
                if 8 <= w <= 720 and 8 <= h <= 480 and w % 2 == 0:
                    expected_pixels = w * h
                    if offset + 4 + expected_pixels <= len(self.current_bnk_data):
                        sample = self.current_bnk_data[offset + 4 : offset + 4 + min(64, expected_pixels)]
                        if len(set(sample)) <= 16:
                            count += 1
                            if count == self.target_index:
                                # THE INJECTION
                                self.current_bnk_data[offset+4 : offset+4+expected_pixels] = self.pending_bin_data
                                self.update_bnk_buffer(self.current_bnk_data)
                                self.pending_bin_data = None # Clear after use
                                return
                            offset += 4 + expected_pixels
                            continue
                offset += 2

        # mode 2 - png (default)
        elif self.png_path:
            self.inject_btn.setEnabled(False)
            
            dither_enabled = self.dither_check.isChecked()
            
            self.worker = InjectionWorker(self.current_bnk_data, self.png_path, self.palette_path, self.target_index, dither_enabled)
            self.worker.progress.connect(self.bar.setValue)
            self.worker.finished.connect(self.update_bnk_buffer)
            self.worker.error.connect(self.fail)
            self.worker.start()

    def update_bnk_buffer(self, new_buffer):
        # update main membuffer
        self.current_bnk_data = new_buffer
        QMessageBox.information(self, "Success!", "Image modified in memory. You can now modify another image or save the file.")
        self.inject_btn.setEnabled(True)
        self.bar.setValue(0)

    def save_bnk(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save File", "output.bin", "mNation Bank or Ready file (*.bnk *.bin)")
        if path:
            with open(path, 'wb') as f:
                f.write(self.current_bnk_data)
            QMessageBox.information(self, "Success!", f"File saved successfully! \nPath: \n{path}")

    def fail(self, err):
        QMessageBox.critical(self, "Oops...", err)
        self.inject_btn.setEnabled(True)
        
    def closeEvent(self, event):
        self.save_config()
        event.accept()

## appinfo
if __name__ == "__main__":
    
    myappid = 'tiny.mBIT26.goatz.v46'
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)

    app = QApplication(sys.argv)
    
    splash_pix = QPixmap(600, 300)
    splash_pix.fill(QColor(0, 0, 0))
    
    painter = QPainter(splash_pix)
    
    title_font = QFont("Segoe UI", 45, QFont.Bold)
    painter.setFont(title_font)
    painter.setPen(Qt.white)
    title_rect = QRect(0, 90, splash_pix.width(), 100)
    painter.drawText(title_rect, Qt.AlignCenter, "mBIT")
    
    loading_font = QFont("Segoe UI", 14)
    painter.setFont(loading_font)
    painter.drawText(QRect(0, 180, splash_pix.width(), 95), Qt.AlignCenter, "Please Wait...")
    
    version_font = QFont("Segoe UI", 11)
    painter.setFont(version_font)
    painter.setPen(QColor("#0099cc"))
    version_rect = QRect(0, splash_pix.height()-40, splash_pix.width()-20, 30)
    painter.drawText(version_rect, Qt.AlignRight, "Version 26.1.0 | 2026 tinygoat")
    
    painter.end() 
    
    splash = QSplashScreen(splash_pix, Qt.WindowStaysOnTopHint)
    splash.show()
    app.processEvents()
    
    window = InjectorWorkbench()
    
    QTimer.singleShot(3, lambda: (splash.finish(window), window.show()))
    
    sys.exit(app.exec_())
    sys.exit(app.exec_())
