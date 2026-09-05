# mNation-bank-image-tool
A GUI tool based on Python and PyQT5 to parse and replace image files off of proprietary mNation ESS bank files. Originally made in April 2026.

## How to use it?

Here are the basics of using this program:

### Step 1: Open the .py, you should see a window spawn like this:

<img width="1001" height="532" alt="step1" src="https://github.com/user-attachments/assets/2df44a60-170a-44ff-a00d-8a22a99c048e" />

### Step 2: Click on the "Open .BNK/.BIN" button, and pick a file, i will pick this one for example, and click on open:

<img width="104" height="114" alt="step2" src="https://github.com/user-attachments/assets/3d9576ee-2cb2-49e1-b3cd-b369eaac0e7f" />

### Step 3: Now you should see the parsed images as how they would normally appear in the ESS hardware!

<img width="1001" height="548" alt="step3" src="https://github.com/user-attachments/assets/96bae738-a187-428f-8ab6-b1412eb7ca05" />

## How does it work?
Thankfully, mNation pretty much gave us *some* details of how this proprietary image works to make this easier, but we do need to do some digging, and it lies on one specific file. The Ready01.bin file.


On a hex editor, we can see that these files always have a 4-byte header, which determines the width/height of the image.
And the next bytes of data are the actual image data, which is indexed, meaning we need to find the palette that the ESS unit uses in order to make up any of the details.
After discovering the palette data, we can begin parsing, starting by first calculating the size of the image using aforementioned 4-byte header, and we can then convert it to a .PNG thanks to the PIL (pillow) library.

For replacing images (and making your own skins) this process works in reverse.

### Ready01.bin
Ready01.bin is a file found in the disc of an mNation ESS player, as mentioned, a proprietary image file, its only purpose is to display a brand logo.
Example of a Ready01 file from a Megapro MP-100N.

<img width="1167" height="163" alt="ready01_crop" src="https://github.com/user-attachments/assets/9b3c5ab0-1ca0-4034-ab15-49944afbb3d2" />

## Dependencies
Python, PyQT5, Pillow






