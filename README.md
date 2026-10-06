# mNation-bank-image-tool
A GUI tool based on Python and PyQT5 to parse and replace image files off of proprietary mNation ESS bank files.

## How do i use it?

Well, here are the basics of using this program:

### Step 1: Open the .py, you should see a window spawn like this:

<img width="1001" height="532" alt="step1" src="https://github.com/user-attachments/assets/2df44a60-170a-44ff-a00d-8a22a99c048e" />
Note: If it doesnt open, please check if you have the required libraries like PyQT5 and PIL (pillow).

### Step 2: Click on the "Open .BNK/.BIN" button, and pick a file, i will pick this one for example, and click on open:

<img width="104" height="114" alt="step2" src="https://github.com/user-attachments/assets/3d9576ee-2cb2-49e1-b3cd-b369eaac0e7f" />

Note: You can open an MNation .BNK file, which contains multiple images inside one file, or a .BIN file, which only contains one image. 

### Step 3: Now you should see the parsed images as how they would normally appear in the original ESS output hardware!

<img width="1001" height="548" alt="step3" src="https://github.com/user-attachments/assets/96bae738-a187-428f-8ab6-b1412eb7ca05" />
Note: If you see garbled images, especially in a .BNK, please ignore them! MNation .BNK files contain more than just images, and unfortunately this script can trip up since the file is so packed together with other contents and have false positives.

## How does it work?
Thankfully, mNation pretty much gave away *some* details of how this proprietary image works to make this easier for us, thanks to them leaving these files unencrypted (very nice). 
BUT we do need to do some more digging, and it lies on one specific file. The Ready01.bin file.

If you drag and drop one of these files on a hex editor, you'll see that these files always have a 4-byte header, which determines the width and height of the image.
And the next bytes of data are the actual image data, which is indexed, meaning we need to find the palette that the ESS unit uses in order to make up any of the details. If you try and open this file, lets say using GIMP's "Raw Data" feature, you'll be able to see what the contents of Ready01 looks like, but in black-n-white, thats no fun isnt it?

After discovering the palette data, we can begin parsing, starting by first calculating the size of the image using aforementioned 4-byte header, then matching the indexes to their respective colors on the palette, and finally, we can then convert it to a .PNG thanks to the PIL (pillow) library.

For replacing images (and making your own skins, thats another story) this process works in reverse.

### Ready01.bin
Ready01.bin is a file found in the disc of an mNation ESS karaoke player, as mentioned, a proprietary image file, its only purpose is to display a brand logo on the attract loop.
Example of a Ready01 file from a Megapro MP-100N, a unit manufactured by MNation.

<img width="1167" height="163" alt="ready01_crop" src="https://github.com/user-attachments/assets/9b3c5ab0-1ca0-4034-ab15-49944afbb3d2" />

## Dependencies
Python, PyQT5, Pillow

## Disclaimer
### Some parts of the code have had assistance with GitHub Copilot, some oddities may crop up.
### I am not responsible to any damage, or crashes inflicted by the end-user on their target device.
