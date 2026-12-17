# Media Frame & Timecode Automation

## Overview

-	Built an automation script using Python, that automates frame positions and filesystem locations in seconds
-	Python code reads proprietary data from Baselight machines to calculate filesystem locations of frames
-	All requests saved to database and can be used for data analysis and worker efficiency
-	Exports are basic CSV files to XLS files with timecode and thumbnail preview uploaded to Vimeo

## Technologies Used

- Python
- MongoDB
- PyMongo
- Argparse
- FFmpeg
- Vimeo
- CSV
- Excel
- Pandas
  
## Installation

1. Install Python and MongoDB
2. Clone the repository
3. Create a Vimeo app here: https://developer.vimeo.com/ and obtain an API key to upload to Vimeo

## Usage

### Import Text Files
`python Timecode_Automation.py --baselight Sample_Input/Baselight_export.txt`

`python Timecode_Automation.py --xytech Sample_Input/Xytech_order.txt`

### Process the Uploaded Video and Output it to Excel File
`python Timecode_Automation.py --process kitchen  aid  (10212026) file 1 test 1.mp4 --output Excel_Sample.xlsx`

### Watermark the Video
`python Timecode_Automation.py --process Sample_Input/kitchen  aid  (10212026) file 1 test 1.mp4 --watermark`

### Exporting Video to Vimeo
`python Timecode_Automation.py --process Sample_Input/kitchen  aid  (10212026) file 1 test 1.mp4 --upload`

### Create CSV Output of Rendered Vimeo Videos
`python Timecode_Automation.py --process Sample_Input/kitchen  aid  (10212026) file 1 test 1.mp4 --vimeoexport`

## Author
Henry Locke

California State University, Northridge – Computer Science
