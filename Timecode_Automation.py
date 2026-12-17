import pymongo
import argparse
import vimeo
import config
import csv
import os
import ffmpeg
import fractions
import openpyxl
from openpyxl.drawing.image import Image

myclient = pymongo.MongoClient("mongodb://localhost:27017/")

#Create DB
mydb = myclient["timecode_automation"]

#Create collections
baselight = mydb["Folder/Frames"]
xytech = mydb["Workorder/Location"]

p = argparse.ArgumentParser()

p.add_argument("--baselight", help="First text file to import into database")
p.add_argument("--xytech", help="Second text file to import into database")
p.add_argument("--process", help="Processes the uploaded video")
p.add_argument("--output", help="Outputs an Excel file")
p.add_argument("--watermark", action="store_true", help="Adds a watermark to the top and bottom left corner")
p.add_argument("--upload", action="store_true", help="Changes the thumbnail of the first two videos") 
p.add_argument("--vimeoexport", action="store_true", help="Exports rendered shots to Vimeo")

args = p.parse_args()

if args.baselight:
    with open(args.baselight, "r") as file:
        content = file.read()

    document = {"file_name": args.baselight, "content": content}

    result = baselight.insert_one(document)

if args.xytech: 
    with open(args.xytech, "r") as file:
        content = file.read()

    document = {"file_name": args.xytech, "content": content}

    result = xytech.insert_one(document)

def createHandles(firstnum, prevnum, fps, total_frames):
    handles = round(fps * 4)

    s_frame = max(0, firstnum - handles)
    e_frame = min(total_frames - 1, prevnum + handles)

    return s_frame, e_frame

def frameToTimecode(frame, fps, start_timecode="00:00:00:00"):
    fps = round(fps)

    h, m, s, f = map(int, start_timecode.split(":"))

    starting_frames = ((h * 3600 + m * 60 + s) * fps + f)

    frame = frame + starting_frames

    hh = frame // (fps * 3600)
    mm = (frame // (fps * 60)) % 60
    ss = (frame // fps) % 60
    ff = frame % fps
    
    return f"{hh:02}:{mm:02}:{ss:02}:{ff:02}"

# make createThumbnail method
def createThumbnail(in_file, frame, fps, output):
    ts = frame / fps
    
    (
        ffmpeg.input(in_file, ss=ts).filter("scale", 96, 74)
        .output(output, vframes=1).run(overwrite_output=True)
    )

# make renderShot method
def renderShot(in_file, start_frame, end_frame, fps, output, folder, path):
    start_time = start_frame / fps
    length = (end_frame - start_frame + 1) / fps

    source = ffmpeg.input(in_file, ss=start_time)

    video = source.video

    if args.watermark:
        
        video = video.drawtext(text=folder, fontsize=24, fontcolor="white", fontfile="C:/Windows/Fonts/simhei.ttf", x=10, y=10,
                               box=1, boxcolor="black@0.5")

        video = video.drawtext(text=path, fontsize=24, fontcolor="white", fontfile="C:/Windows/Fonts/simhei.ttf", x=10, y="h-th-10",
                               box=1, boxcolor="black@0.5")
    
    ffmpeg.output(video, source.audio, output, t=length, vcodec="libx264", acodec="aac"
                  ).run(overwrite_output=True)
    
# vimeo upload method
def vimeoUpload(video):
    # Personal Vimeo information is stored in config.py
    v = vimeo.VimeoClient(
        token=config.ACCESS_TOKEN,
        key=config.CLIENT_ID,
        secret=config.CLIENT_SECRET
    )

    uri = v.upload(video, data={
        "name": os.path.basename(video), 
        "description": "Media Frame & Timecode Automation Rendered Shot"
    })

    return uri

def vimeoCSV():
    v = vimeo.VimeoClient(
        token=config.ACCESS_TOKEN,
        key=config.CLIENT_ID,
        secret=config.CLIENT_SECRET
    )

    with open("vimeo_output.csv", "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["Title", "URI", "Public Link", "Status"])

        url = "/me/videos?per_page=100"

        while url:
            response = v.get(url)
            response.raise_for_status()

            data = response.json()

            for video in data["data"]:
                title = video["name"]
                uri = video["uri"]
                link = video["link"]
                status = video["status"]

                writer.writerow([title, uri, link, status])

            url = data.get("paging", {}).get("next")

        print("Vimeo videos exported to CSV file!")

def replaceThumbnail(uri, image):
    v = vimeo.VimeoClient(
        token=config.ACCESS_TOKEN,
        key=config.CLIENT_ID,
        secret=config.CLIENT_SECRET
    )

    v.upload_picture(uri, image, activate=True)

    print("Special guest added:", uri)

# Running --process runs the entire program
if args.process:
    in_file = args.process

    bl = baselight.find_one(sort=[("_id", -1)])
    xy = xytech.find_one(sort=[("_id", -1)])

    xytechfolderlist = []
    baselightfilelist = []
    csvlist = []
    workorder_info = {}

    for line in bl["content"].splitlines():
        #make sure can parse the line
        if " " in line:
            #check that each line is printed and each line is parsed by space
            baselightfilelist.append(line.strip())

    for line in xy["content"].splitlines():
        line = line.strip()

        #check for strings with "/" in them and save to list
        if "/" in line:
            #finalize with a list of folders
            xytechfolderlist.append(line)
        
        elif line.startswith("Xytech Workorder"):
            workorder_info["Workorder"] = line.split()[-1]
        
        elif ":" in line:
            key, val = line.split(":", 1)

            if key in ["Producer", "Operator", "Job"]:
                workorder_info[key] = val.strip()

    probe = ffmpeg.probe(in_file)

    video = next(stream for stream in probe["streams"]
                 if stream["codec_type"] == "video")
    
    total_frames = int(video["nb_frames"])

    fps = float(fractions.Fraction(video["avg_frame_rate"]))

    timecode = video.get("tags", {}).get("timecode")

    if timecode is None:
        timecode = probe["format"].get("tags", {}).get("timecode", "00:00:00:00")

    #before work start with KISS simple data set
    #work on column1: folder swap
    for string in baselightfilelist:

        folderspaces = string.split() # split into spaces, 0, 1, 2, etc
        folder = folderspaces[0]

        thisfolder = folder.strip("/").split("/")
        #remove 0 slot of thisfolder and then put the rest of the string together for temppath with "/" 
        del thisfolder[0]
        temppath = "/".join(thisfolder) 

        path = None

        #loop through xytechfolderlist[] match temppath with each line
        for xytechfolderlistfile in xytechfolderlist:
            # check if temppath in folderlist
            if temppath in xytechfolderlistfile:
                path = xytechfolderlistfile
                break
        if path is None:
            print("Path is not set, lets process the numbers")
            continue

        nums = []

        for num in folderspaces[1:]:
            if num.isdigit():
                frame_num = int(num)

                if 0 <= frame_num < total_frames:
                    nums.append(frame_num)
        
        nums = sorted(set(nums))

        if not nums:
            continue

        firstnum = nums[0]
        previousnum = nums[0]

        # create another loop for nums
        for tempnum in nums[1:]:

            if tempnum == previousnum + 1:
                previousnum = tempnum
            else:
                if firstnum == previousnum:
                    range = firstnum
                else:
                    range = f"{firstnum}-{previousnum}"

                print(path, range)
                
                start_frame, end_frame = createHandles(firstnum, previousnum, fps, total_frames)

                start_time = frameToTimecode(start_frame, fps, timecode)
                end_time = frameToTimecode(end_frame, fps, timecode)

                csvlist.append((path, range, start_frame,
                                end_frame, start_time, end_time, folder))

                firstnum = tempnum
                previousnum = tempnum

        # if end of range
        if firstnum == previousnum:
            range = firstnum
        else:
            range = f"{firstnum}-{previousnum}"
        start_frame, end_frame = createHandles(firstnum, previousnum, fps, total_frames)

        start_time = frameToTimecode(start_frame, fps, timecode)
        end_time = frameToTimecode(end_frame, fps, timecode)

        csvlist.append((path, range, start_frame, 
                        end_frame, start_time, end_time, folder))

    if args.upload or args.watermark:        
        os.makedirs("Rendered_Shots", exist_ok=True)

        for i, row in enumerate(csvlist, start=1):
            path = row[0]
            start_frame = row[2]
            end_frame = row[3]
            folder = row[6]

            output = f"Rendered_Shots/shot_{i}.mp4"

            #call renderShot method
            renderShot(in_file, start_frame, end_frame, fps, output, folder, path)
            
            # Changes the thumbnail of the first two Vimeo videos
            if args.upload:
                uri = vimeoUpload(output)

                # Add images to directory
                if i == 1:
                    replaceThumbnail(uri, "Special_guest_1.jpg")

                if i == 2:
                    replaceThumbnail(uri, "Special_guest_2.jpg")
    
    if args.output:
        wb = openpyxl.Workbook()
        ws = wb.active

        headers = ["Workorder", "Producer", "Operator", "Job"]

        ws.append(headers)
        ws.append([workorder_info.get(key, "") for key in headers])

        ws.append([])

        ws.append(["Location", "Frame Range", "Timecode Range", "Thumbnail"])

        os.makedirs("Thumbnails", exist_ok=True)

        for i, row in enumerate(csvlist, start=5):
            
            path = row[0]
            frame_range = row[1]
            start_frame = row[2]
            end_frame = row[3]
            start_tc = row[4]
            end_tc = row[5]

            timecode_range = f"{start_tc}-{end_tc}"

            ws.append([path, frame_range, timecode_range])
            
            thumbnail = f"Thumbnails/thumbnail_{i-4}.png"

            m_frame = (start_frame + end_frame) // 2

            createThumbnail(in_file, m_frame, fps, thumbnail)

            img = Image(thumbnail)

            ws.add_image(img, f"D{i}")

            ws.row_dimensions[i].height = 60
        
        ws.column_dimensions["A"].width = 50
        ws.column_dimensions["B"].width = 20
        ws.column_dimensions["C"].width = 32
        ws.column_dimensions["D"].width = 15

        wb.save(args.output)

# Exports rendered shots to Vimeo
if args.vimeoexport:
    vimeoCSV()



