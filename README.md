# mNation-bank-image-tool
An Open-source GUI tool based on Python and PyQT5 to parse and replace image files off of proprietary mNation ESS bank files.

## How do i use it?

Well, here are the basics of using this program:

## Step 1: Open the .py, you should see a window spawn like this:

<img width="720" height="406" src=screenshots/1.png/>

Note: If it doesn't open, please check if you have the required libraries from [here](#libs). If not, please install them.

## Step 2: Click on the "Open .BNK/.BIN" button, and pick a file, i will pick this one for example, and click on open:

<img width="480" height="183" src=screenshots/2.png/>

Note: You can open an MNation .BNK file, which contains multiple images inside one file, or a .BIN file, which only contains one image.

## Step 3: Now you should see the parsed images as how they would normally appear on the original hardware!

<img width="720" height="415" src=screenshots/3.png/>

Note: If you see garbled images, especially in a .BNK, please ignore them! MNation .BNK files contain more than just images, and unfortunately this script can trip up since the file is so packed together with other contents (bitmap font data, song/artist titles, etc...) and thus, this tool can and will have false positives.

Another Note: If there are no images visible/blank, or have no color when viewed (black and white), please re-grab another copy of the palette.txt file from this repo. Running this tool without the presence of a palette.txt results in the issue of the images not appearing or lacking color.

## How does it work?
Thankfully, mNation pretty much gave away *some* details of how this proprietary image works to make this easier for us, thanks to them leaving these files unencrypted (very nice). 
BUT we do need to do some more digging, and it lies on one specific file. The Ready01.bin file.

If you drag and drop one of these files on a hex editor, you'll see that these files always have a 4-byte header, which determines the width and height of the image.
And the next bytes of data are the actual image data, which is indexed, meaning we need to find the palette that the ESS unit uses in order to make up any of the details. If you try and open this file, lets say using GIMP's "Raw Data" feature, you'll be able to see what the contents of Ready01 looks like, but in black-n-white.

<img src=screenshots/blacknwhite.png/>

thats no fun isnt it?

After discovering the palette data, we can finally begin parsing, starting by first calculating the size of the image using aforementioned 4-byte header, then matching the indexes to their respective colors on the palette through the palette.txt file, and finally, we can then convert it to a .PNG through the PIL (pillow) library.

For replacing images (and making your own skins, thats another story) this process works in reverse.

### Ready01.bin
Ready01.bin is a file found in the disc of an mNation ESS karaoke player, as mentioned, a proprietary image file, its only purpose is to display a brand logo on the attract loop.
Example of a Ready01 file from a Megapro MP-100N, a unit manufactured by MNation.

<img width="360" height="50" src=screenshots/ready.png/>

## <span id="libs">Dependencies</span>
Python, PyQT5, Pillow, Palette file (included in the repo)

## Disclaimer
<h3>Some parts of the code have had assistance with GitHub Copilot, some oddities may crop up.
I am not responsible to any damage, or crashes inflicted by the end-user on their target device.</h3>
