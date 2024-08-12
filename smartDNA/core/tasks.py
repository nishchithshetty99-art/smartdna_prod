import csv
import cv2
import xlrd
import qrcode
import os,sys
import ntpath
import cairosvg
import io, base64
import glob, json
from PIL import Image
import zipfile
import subprocess
from pdf2image import convert_from_path
import math
import threading
import shutil
import xml.etree.ElementTree as ET
import svgwrite

lock = threading.Lock()

import numpy as np
import smtplib
from django.conf import settings
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from django.core.mail import EmailMessage

from reportlab.graphics import renderPDF
from reportlab.graphics import renderPM
from svglib.svglib import svg2rlg

PROJECT_PATH = os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0]
WORK_PATH = os.path.join(PROJECT_PATH,"smartDNA")
MEDIA_PATH = os.path.join(WORK_PATH,"media")

QR_GEN_PATH = os.path.join(WORK_PATH,"iqrGeneration")
SESSION_FOLDER = os.path.join(QR_GEN_PATH,"sessionFolders")
SVG_FOLDER = os.path.join(QR_GEN_PATH,"SVGs")

settings_file_path = PROJECT_PATH + 'smartDNA/iqrGeneration/status.json'

output_svg = os.path.join(QR_GEN_PATH,"output.svg")

def createQR(sessionId, qr_value, current_pdf, excelLoc,baseURL):
    projectPath = QR_GEN_PATH
    
    # if excelLoc != None:
    #     Folder_Name = excelLoc.split("\\")[-1][:-4]
    # else:
    Folder_Name = sessionId
        
    img_dir = os.path.join(projectPath, Folder_Name)
    
    qr = qrcode.QRCode(
        version=2,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=2,
        border=4,
    )
    
    if not qr_value == "":
        if (baseURL != None and baseURL != "None"):
            qr_value = str(baseURL) + "/" +str(qr_value)
        else:
            qr_value = str(qr_value)
        qr.add_data(qr_value, optimize=0)
        qr.make(fit=True)
        img = qr.make_image()
        file_name = str(current_pdf) + ".png"
        
        if (
            (os.path.isdir((os.path.join(projectPath, Folder_Name))) == False)
            and (os.path.isdir((os.path.join(img_dir, "qr_images"))) == False)
            and (os.path.isdir((os.path.join(img_dir, "iqr_pdf"))) == False)
        ):
            sessionPath = os.path.join(projectPath, Folder_Name)
            os.mkdir(os.path.join(projectPath, Folder_Name))
            os.mkdir(os.path.join(img_dir, "qr_images"))
            os.mkdir(os.path.join(img_dir, "iqr_pdf"))
            os.mkdir(os.path.join(img_dir, "Batches"))
            # subprocess.run(['sudo', 'chmod', '-R', '777', sessionPath], check=True)
        projectPath = os.path.join(img_dir, "qr_images")
        file_name = os.path.join(projectPath, file_name)
        img.save(file_name)
        return file_name

def get_svg_height(svg_file):
    # Parse the SVG file
    tree = ET.parse(svg_file)
    root = tree.getroot()

    # Find the SVG element and extract its height attribute
    svg_height = None
    for elem in root.iter('{http://www.w3.org/2000/svg}svg'):  # Assuming SVG namespace is used
        svg_height = elem.attrib.get('height')
        break  # Assuming there is only one SVG element

    return svg_height

def add_image_to_svg(existing_svg, image_path, output_svg, isReelId, qrValue,labelSize,color):
    # Open the existing SVG file
    with open(existing_svg, "r") as f:
        existing_content = f.read()
    
    # Load the image with Pillow
    with Image.open(image_path) as img:
        # Convert the image to a base64 string
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        img_width, img_height = img.size
        image_base64 = base64.b64encode(buffer.getvalue()).decode("utf-8")

    qrValue = str(qrValue) 
    if(len(qrValue) < 6):
        qrValue = str(qrValue).zfill(7)
        
    if labelSize == '10mm':   
        if isReelId:
            image_svg = f'<image x="480" y="900" width="70%" height="70%" xlink:href="data:image/png;base64,{image_base64}"/>'
            text_svg = f'<text x="35%" y="90%" font-family="Times New Roman" font-size="160" fill="black">{qrValue}</text>'
        else:
            image_svg = f'<image x="540" y="140" width="50%" height="50%" xlink:href="data:image/png;base64,{image_base64}"/>'
            text_svg = f'<text x="36%" y="90%" font-family="Times New Roman" font-size="140" fill="black">{qrValue}</text>'
    else:
        if isReelId:
            image_svg = f'<image x="480" y="900" width="70%" height="70%" xlink:href="data:image/png;base64,{image_base64}"/>'
            text_svg = f'<text x="36%" y="90%" font-family="Times New Roman" font-size="250" fill="black">{qrValue}</text>'
        else:
            image_svg = f'<image x="690" y="90" width="50%" height="50%" xlink:href="data:image/png;base64,{image_base64}"/>'
            text_svg = f'<text x="33%" y="92%" font-family="Times New Roman" font-size="250" fill="black">{qrValue}</text>'
    
    # Calculate SVG canvas dimensions
    svg_width = "100%"  # Example width of the SVG canvas
    svg_height = "100%"  # Example height of the SVG canvas
    
    # combined_svg = image_svg + text_svg + rectangle_svg
    # modified_content = existing_content.replace("</svg>", combined_svg + "</svg>", 1)
    
    # modified_content = existing_content.replace("</svg>", f'{image_svg}</svg>', 1)
    # modified_content = modified_content.replace("</svg>", f'{text_svg}</svg>', 1)
    # modified_content = modified_content.replace("</svg>", f'{rectangle_svg}</svg>', 1)
    if isReelId:
        combined_svg = f"{image_svg} {text_svg}"
    else:
        if labelSize == '10mm': 
            rectangle_svg = f'<rect x="0" y="0" width="{svg_width}" height="{svg_height}" stroke="{color}" stroke-width="20%" fill="none"/>'
            combined_svg = f"{image_svg} {text_svg} {rectangle_svg}"
        else:
            rectangle_svg = f'<rect x="0" y="0" width="{svg_width}" height="{svg_height}" stroke="{color}" stroke-width="15%" fill="none"/>'
            combined_svg = f"{image_svg} {text_svg} {rectangle_svg}"        
        
    modified_content = existing_content.replace("</svg>", combined_svg + "</svg>", 1)
    
    with open(output_svg, "w") as f:
        f.write(modified_content)

def genNonSeqQrCodes(sessionId,excelLoc, qrCodeCol, reelSize,reelIdColumn,svgType,email,labelSize,color, baseURL):
    try:
        # Updating generation status for session
        json_string = readJsonData()
        jsonData = json.loads(json_string)
        for data in jsonData:
            data['generating'] = "Yes"
        updatedJson = json.dumps(jsonData, indent=4)
        addJsonData(updatedJson)
        
        # Generation Begins
        stamp_count = 1
        reelNo = 1
        reel_index = 1
        iqrDir = os.path.join(QR_GEN_PATH,sessionId)
        pdfPath = os.path.join(iqrDir,"iqr_pdf")
        # outputPath = os.path.join(iqrDir,"Batches")
        outputPath = os.path.join(MEDIA_PATH,"generatedIQR")
        outputName = os.path.join(outputPath,sessionId+'.zip')
        pdfImagePath = os.path.join(iqrDir,"pdfImages")
        
        # book = xlrd.open_workbook(file_contents=excelLoc.read())
        book = xlrd.open_workbook(excelLoc)
        sh = book.sheet_by_index(0)
        for i in range(0, sh.nrows):
            fileNumber = i
            cols = get_cell_string(sh.cell(i, 0)) 
            qrVal = get_cell_string(sh.cell(i, qrCodeCol-1)) 
            reelId =  get_cell_string(sh.cell(i, reelIdColumn-1))  
            total_rows = sh.nrows
            
            print(qrVal)
            
            if stamp_count == 1:
                imgName = createQR(sessionId, qrVal, fileNumber, None, None)
                createPDF(None,reelId,iqrDir,imgName,fileNumber,True,reel_index,None,None,None)
                reel_index += 1
                fileNumber += 1
                
                imgName = createQR(sessionId, qrVal, fileNumber, None, None)
                createPDF(None,reelId,iqrDir,imgName,fileNumber,True,reel_index,None,None,None)
                reel_index += 1
                fileNumber += 1
                
                imgName = createQR(sessionId, qrVal, fileNumber, None,None)
                createPDF(None,reelId,iqrDir,imgName,fileNumber,True,reel_index,None,None,None)
                reel_index += 1
                fileNumber += 1

            if (int(reelNo) == int(reelSize)):
                imgName = createQR(sessionId, qrVal, fileNumber, None,None)
                createPDF(None,reelId,iqrDir,imgName,fileNumber,True,reel_index,None,None,None)
                reel_index += 1
                fileNumber += 1
                
                imgName = createQR(sessionId, qrVal, fileNumber, None,None)
                createPDF(None,reelId,iqrDir,imgName,fileNumber,True,reel_index,None,None,None)
                reel_index += 1
                fileNumber += 1
                
                imgName = createQR(sessionId, qrVal, fileNumber, None,None)
                createPDF(None,reelId,iqrDir,imgName,fileNumber,True,reel_index,None,None,None)
                reel_index += 1
                fileNumber += 1

            imgName = createQR(sessionId, qrVal, qrVal, None,baseURL)
            if (baseURL != None and baseURL != "None"):
                qrVal = str(baseURL) + "/" +str(qrVal)
            else:
                qrVal = str(qrVal)
            curVal = calAngle(qrVal)
            curVal = 360 - curVal
            createPDF(curVal,qrVal,iqrDir,imgName,fileNumber,False,stamp_count,svgType,labelSize,color)
            fileNumber += 1        

            if stamp_count == reelSize:
                stamp_count = 1
                reelNo = 1
                reel_index = 1
            else:
                stamp_count += 1
                reelNo += 1
        print("Non-Sequential Generation Completed") 
        zipFiles(pdfPath,outputName)
        angleCheck = pdfCheck(pdfImagePath,pdfPath)
        if (angleCheck == 1):
            message = "PDFs is Tampered"
        else:
            message = "Generation was Successful"
        removeJsonData(sessionId)
        # message = "Generation was Successful"
        mailalert(0,outputName,email,message)
    except Exception as e:
        mailalert(1,outputName,email,"Error occured while generating " + str(e))
        print("Error in Non sequential Gen ",e)
  
def genSeqQrCodes(sessionId,qrValue, reelSize,svgType,email,totalLabels,labelSize,color, baseURL):
    try:
        print("Generating Sequential QR Code")
        # Updating generation status for session
        json_string = readJsonData()
        jsonData = json.loads(json_string)
        for data in jsonData:
            data['generating'] = "Yes"
        updatedJson = json.dumps(jsonData, indent=4)
        addJsonData(updatedJson)
        print("1")
        # Generation beginss
        reelNo = 1
        reel_index = 1
        stamp_count = 1
        iqrDir = os.path.join(QR_GEN_PATH,sessionId)
        pdfPath = os.path.join(iqrDir,"iqr_pdf")
        # outputPath = os.path.join(iqrDir,"Batches")
        outputPath = os.path.join(MEDIA_PATH,"generatedIQR")
        outputName = os.path.join(outputPath,sessionId+'.zip')
        pdfImagePath = os.path.join(iqrDir,"pdfImages")
        print("2")
        reelId = "None"
        for i in range(totalLabels):
            pdf_no = i
            fileNumber = i
            qrVal = qrValue + i
            group_start = (i // reelSize) * reelSize + 1
            group_end = min(group_start + reelSize - 1, totalLabels)
            #reelId = "R" + str(group_start) + "-" + str(group_end)
            reelId = str(group_start) + "-" + str(group_end) + "-R"
            print(reelId)
            if (stamp_count == 1):
                print("first 3")
                imgName = createQR(sessionId, qrVal, i, None,None)
                createPDF(None,reelId,iqrDir,imgName,fileNumber,True,reel_index,None,None,None)#createPDF(None,reelId,iqrDir,imgName,pdf_no,True,reel_index,None)
                reel_index += 1
                fileNumber += 1
                
                imgName = createQR(sessionId, qrVal, i, None,None)
                createPDF(None,reelId,iqrDir,imgName,fileNumber,True,reel_index,None,None,None)
                reel_index += 1
                fileNumber += 1
                
                imgName = createQR(sessionId, qrVal, i, None,None)
                createPDF(None,reelId,iqrDir,imgName,fileNumber,True,reel_index,None,None,None)
                reel_index += 1 
                fileNumber += 1
                
            if (int(reelNo) == int(reelSize)):
                print("last 3")
                imgName = createQR(sessionId, qrVal, i, None,None)
                createPDF(None,reelId,iqrDir,imgName,fileNumber,True,reel_index,None,None,None)
                reel_index += 1
                fileNumber += 1
                imgName = createQR(sessionId, qrVal, i, None,None)
                createPDF(None,reelId,iqrDir,imgName,fileNumber,True,reel_index,None,None,None)
                reel_index += 1
                fileNumber += 1
                imgName = createQR(sessionId, qrVal, i, None,None)
                createPDF(None,reelId,iqrDir,imgName,fileNumber,True,reel_index,None,None,None)
                reel_index += 1
                fileNumber += 1

            imgName = createQR(sessionId, qrVal, qrVal, None,baseURL)
            if (baseURL != None and baseURL != "None"):
                qrVal = str(baseURL) + "/" +str(qrVal)
            else:
                qrVal = str(qrVal)
            curVal = calculate_angle(qrVal)
            createPDF(curVal,qrVal,iqrDir,imgName,fileNumber,False,stamp_count,svgType,labelSize,color)
            fileNumber += 1
                        
            if stamp_count == reelSize:
                stamp_count = 1
                reelNo = 1
                reel_index = 1
            else:
                stamp_count += 1
                reelNo += 1
        print("Sequential Generation Completed")
        zipFiles(pdfPath,outputName)
        angleCheck = pdfCheck(pdfImagePath,pdfPath)
        if (angleCheck == 1):
            message = "PDFs is Tampered"
        else:
            message = "Generation was Successful"
        # message = "Generation was Successful"
        mailalert(0,outputName,email,message)
        removeJsonData(sessionId)
    except Exception as e:
        mailalert(1,outputName,email,"Error occured while generating " + str(e))
        print("Sequential generation error :- " , e)

def createPDF(angVal,qrVal,iqrDir,imgName,pdf_no,isReelId,reel_index,svgType,labelSize,color):
    print("SVG NAME " + str(angVal))
    iqr_path = os.path.join(iqrDir,"iqr_pdf")
    pdf_no = str(pdf_no).zfill(7)
    reel_index = str(reel_index).zfill(6)
    if not isReelId:
        label_type = os.path.join(SVG_FOLDER,labelSize)
        svg_path = os.path.join(label_type,svgType)
        svg_file = os.path.join(svg_path,str(angVal)+".svg") 
        if "/" in qrVal:
            values = qrVal.split("/")
            qrVal = values[-1]
            if qrVal == '':
                qrVal = values[-2]
        if len(qrVal) > 50:
            qrVal = qrVal[:10]
        outputPDF = os.path.join(iqr_path,str(pdf_no) + "-" + str(reel_index) + "-" + str(qrVal) + ".pdf")
        outputSVG = os.path.join(iqr_path,str(pdf_no) + "-" + str(reel_index) + "-" + str(qrVal) + ".svg")
        add_image_to_svg(svg_file, imgName, output_svg,isReelId,qrVal,labelSize,color)
        cairosvg.svg2pdf(file_obj=open(output_svg, "rb"), write_to=outputPDF)
        with open(output_svg, "r") as f:
            existing_content = f.read()
            with open(outputSVG, 'w') as svg_output_file:
                svg_output_file.write(existing_content)
    else:
        svg_file = os.path.join(SVG_FOLDER,str('ReelID')+".svg") 
        outputPDF = os.path.join(iqr_path,str(pdf_no) + "-" + str(reel_index) + "-R" + str(qrVal) + ".pdf")  
        add_image_to_svg(svg_file, imgName, output_svg,isReelId,qrVal,labelSize,color)
        cairosvg.svg2pdf(file_obj=open(output_svg, "rb"), write_to=outputPDF)

def calculate_angle(hexval):
    s_text = str(hexval)
    s_asc = ''.join(str(ord(char)) for char in s_text)
    r_string = s_asc[-4:]
    l_string = s_asc[:4]
    final_string = r_string + l_string
    int_val = int(final_string)
    angle = abs(int_val) % 360
    print(angle)
    return angle

# Mod Function (Helper function)
def Xmod(Number, Divisor):
    num = abs(Number)
    div = abs(Divisor)
    xmod = num - (int(num / div) * div)
    return xmod

# Get Angle from filename
def calAngle(fname):
    value = str(fname)
    sasc = ""
    for i in value:
        val = ord(i)
        sasc += str(val)
    lStr = sasc[:4]
    rStr = sasc[-4:]
    finalStr = rStr + lStr
    intVal = int(finalStr)
    angle = Xmod(intVal, 360)
    rotAngle = 360 - angle
    return rotAngle

def check_excel(excel_loc, qr_code_col, reel_id_col,totalLabels):
    try:
        workbook = xlrd.open_workbook(excel_loc)
        sheet = workbook.sheet_by_index(0)  # Assuming you are working with the first sheet
        for row_index in range(sheet.nrows):
            qr_value = sheet.cell_value(row_index, int(qr_code_col - 1))
            reel_id_value = sheet.cell_value(row_index, int(reel_id_col - 1))
            total_rows = sheet.nrows
            if not int(total_rows) == totalLabels:
                return "Total No. of Labels doesn't match in excel!"
            # Check QR code and reel ID values
            if not qr_value or qr_value == "":
                return "No QR present!"
            # Additional checks for reel ID if needed
            if not reel_id_value or reel_id_value == "":
                return "No Reel ID present!"
        return "Valid Excel"
        pass
    except Exception as e:
        print("Check excel error - " ,e)
        return "Server Error"
   
def resetStatus():
    with open(settings_file_path, 'r') as f:
        data = json.load(f)
        data["qrGenerating"]="false"
    with open(settings_file_path, 'w') as f:
        json.dump(data, f)
        
def get_cell_string(cell):
    try:
        if not cell.value or cell.ctype == xlrd.XL_CELL_BLANK or cell.ctype == xlrd.XL_CELL_ERROR:
            return None
        elif cell.ctype == xlrd.XL_CELL_BOOLEAN:
            return 1 if cell.value else 0
        elif cell.ctype == xlrd.XL_CELL_DATE or cell.ctype == xlrd.XL_CELL_TEXT:
            return str(cell.value)
        elif cell.ctype == xlrd.XL_CELL_EMPTY:
            return ""
        elif cell.ctype == xlrd.XL_CELL_NUMBER:
            return str(int(cell.value))
    except:
        return ""
    return None

def addJsonData(jsonData):   
    try:
        with lock:
            with open(PROJECT_PATH + 'smartDNA/iqrGeneration/generationData.json', 'w') as f:
                f.write(jsonData)
    except Exception as e:
        print ("Adding json erro ",e)

def readJsonData():
    try:
        with lock:
            with open(PROJECT_PATH + 'smartDNA/iqrGeneration/generationData.json', 'r') as f:
                json_string = f.read()
                return json_string
    except Exception as e:
        return None
        print(e)
 
def removeJsonData(sessionId):
    print("CALLED REMOVE")
    try:
        # with lock:
        json_string = readJsonData()
        jsonData = json.loads(json_string)
        for item in jsonData[:]:  # Use a copy of the list to avoid modifying it while iterating
            if item["sessionId"] == sessionId:
                jsonData.remove(item)
        updatedJson = json.dumps(jsonData, indent=4)
        addJsonData(updatedJson) 
        print("Json deleted!!!")
    except Exception as e:
        print ("Remove Json Error " ,e)
 
def writeExcel(excel_file):
    from openpyxl import load_workbook, Workbook
    try:
        workbook = load_workbook(excel_file, read_only=True)
        storagePath = PROJECT_PATH + 'smartDNA/iqrGeneration/excelFile/'+excel_file.name
        
        sheet = workbook.active

        new_workbook = Workbook()
        new_sheet = new_workbook.active

        for row in sheet.iter_rows(values_only=True):
            new_sheet.append(row)
            
        new_workbook.save(storagePath)
                
        return storagePath        
    except Exception as e:
        print("Excel wrtie error ",e)
        return None      
 
def mailalert(flg, pdfLoc, email,data):
    print(email)
    sender_email = "alert@linksmartdna.com"
    receiver_email = [email]
    password = "tisco123"
    try:
        message = MIMEMultipart()
        if flg != 0:
            msg = data
        else:
            msg =  data#"Non Clonable QR successfully generated!"
            # Construct the download link
            outputName = pdfLoc.split("/")
            outputName = outputName[-1]
            # http://3.17.13.62:8001/admin/
            download_link = f'<a href="http://ec2-43-204-110-122.ap-south-1.compute.amazonaws.com:8001/download/zipfile/{outputName}" download>Download the zip file</a>'
            #download_link = f'<a href="http://3.17.13.62:8001/download/zipfile/{outputName}" download>Download the zip file</a>'
            # Append the download link to the email body
            msg += f"  {download_link}"
        message.attach(MIMEText(msg, "html"))
        message["From"] = sender_email
        message['To'] = ", ".join(receiver_email)
        message['Subject'] = "Non-Clonable Generation"
        email_session = smtplib.SMTP('smtp.office365.com', 587)
        email_session.starttls()
        email_session.login(sender_email, password)
        email_session.sendmail(sender_email, receiver_email, message.as_string())
        email_session.quit()
        print("YOUR MAIL HAS BEEN SENT SUCCESSFULLY")
    except Exception as e:
        print("Error:", e)
        
def zipFiles(pdfPath, outputPath):
    try:
        with zipfile.ZipFile(outputPath, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for foldername, subfolders, filenames in os.walk(pdfPath):
                for filename in filenames:
                    if filename.lower().endswith('.pdf'):
                        filepath = os.path.join(foldername, filename)
                        arcname = os.path.relpath(filepath, pdfPath)
                        zipf.write(filepath, arcname)

        print("PDF files zipped successfully.")
    except Exception as e:
        print("Zip Error:", e)

def pdfToImages(imgDes, pdfPath):
    try:
        if(os.path.isdir(imgDes) == False):
            os.mkdir(imgDes)
        all_files = glob.glob(os.path.join(pdfPath,'*.pdf'))
        random_list = np.random.choice(all_files, 10, replace=False)

        print(random_list)
        for filename in random_list:
            fname = filename.split('/')
            fname = fname[-1]
            fname = fname[:-4]
            # print(fname + '------------' + filename)
            images = convert_from_path(filename, dpi=600)
            for i, image in enumerate(images):
                image.save(f"{imgDes}/{fname}.jpg", "PNG")
        pass
    except Exception as e:
        print ("PDF to image Error " ,e )

def getImgAngle(imgDes):
    try:
        print("Checking for Tampering!!!!!!!!!!!!!!")
        flag = 0 
        thresh = 20
        all_imgs = glob.glob(os.path.join(imgDes,'*.jpg'))
        print(len(all_imgs))
        for f in all_imgs:
            circle = [[],[],[],[],[]]
            relevant = [[],[]]
            final_sort = []
            sorted_contours = []
            print("FILE NAME -->" +f)
            try:
                #Saved in the same relative location
                img = cv2.imread(f)
                img2 = cv2.imread(f)
                #chk'ing QRcode from extarced image at 600 DPI from vector graphics (PDF)
                img = cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
                cv2.threshold(img, thresh, 225, cv2.THRESH_BINARY)
                contours,__ = cv2.findContours(img,cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
                img_contours = np.zeros(img2.shape)
                sorted_contours= sorted(contours, key=cv2.contourArea, reverse= True)
                NC =0
                print (" SORTED CONTOUR")
                for cnt in sorted_contours:
                    area= cv2.contourArea(cnt)
                    x,y,w,h = cv2.boundingRect(cnt)
                    conditions = [
                                abs(w-h) < 2,
                                ((w*h)/cv2.contourArea(cnt)) > 1.20,
                                cv2.contourArea(cnt) > 50
                                ]

                   # 1.10 <--- 1.20, 80 <--100
                     
                    if  all (conditions):     
                        circle[0].append(cnt)
                        circle[1].append(100)
                        circle[2].append(x)
                        circle[3].append(y)
                        circle[4].append(w)
                    else :
                        NC=NC+1
                
                print ("Circles!")                                         
                for i in range(0,len(circle[0]),1):
                    for j in range(i+1,len(circle[0])-1,1):
                        conditions = [
                                abs(circle[2][i] - circle[2][j]) < 8,
                                abs(circle[3][i] - circle[3][j]) < 8,
                                (cv2.contourArea(circle[0][i]) / cv2.contourArea(circle[0][j])) > 0.80
                                ]
                        if all(conditions):
                            circle[4][j]=9999
                        else :
                            NC=NC+1
                             
                print ("APPENDING ")  
                for i in range(0,len(circle[0]),1):
                    if (circle[4][i] != 9999):
                        relevant[0].append(circle[0][i])

                cv2.drawContours(img_contours, relevant[0], -1, (0,255,0), 1)
                sorted_contours= sorted(relevant[0], key=cv2.contourArea, reverse= True)
                length = len(relevant[0])

                x,y,w,h = cv2.boundingRect(sorted_contours[0])
                bigx = round(x+w/2)
                bigy = round((y+h/2))
                pt = (bigx,bigy)

                print ("Sorted CONTOURS LOOP")  
                for i in range (1, len(sorted_contours) , 1):
                    x,y,w,h = cv2.boundingRect(sorted_contours[i])
                    conditions = [
                            abs((x+w/2) - bigx) < 5,
                            abs((y+h/2) - bigy) < 5 
                            ]
                    if all(conditions):
                        print ("removing con centric")
                    else :
                        final_sort.append(sorted_contours[i])
                            
                x,y,w,h = cv2.boundingRect(final_sort[0])   
                staticx = round(x+w/2)
                staticy = round(y+h/2)

                print ("Final Contour list " + str(len(final_sort)))
                x,y,w,h = cv2.boundingRect(final_sort[12])
                print ("SNEHITH 111") 
                refx = round(x+w/2)
                refy = round(y+h/2)
                # img = cv2.imread("img_contours")
                # cv2.imwrite("/tmp/ouput.png",img_contours)
                # cv2.imwrite("/tmp/ouput1.png",img2)
                angle = math.degrees( math.atan2((bigy - staticy),(bigx -  staticx)) - math.atan2((bigy - refy), round(bigx - refx)))
                angle = round(360 - angle)
                if angle > 360:
                    angle = angle - 360
                print(angle)
                imgName=f.split("\\")[-1][:-4]
                imgName = imgName.split('-')
                calulateAngle= calAngle(imgName[1])
                print ("Calculated Angle " + str(calulateAngle) + " -- " + str(angle))
                if calulateAngle != angle:
                    flag = 1
            except IOError:
                print ("mello")
                pass
            return flag
    except Exception as e:
        print("Angle check erro " ,e)
 
def getArtefactAngle(inBlackdot, refcircle, big):
    diffY = inBlackdot.y - big.y
    cendist_temp = math.sqrt((inBlackdot.x - big.x)**2 + diffY**2)
    inblack_centerAngle = 0#math.degrees(math.acos(abs(diffY) / cendist_temp))
    iqr_tanr2c = (big.x - refcircle.x) / (big.y - refcircle.y)
    perpendicular_dist = abs((inBlackdot.x - inBlackdot.y * iqr_tanr2c - refcircle.x + refcircle.y * iqr_tanr2c) / math.sqrt(1 + iqr_tanr2c**2))
    inblack_centerAngle = math.degrees(math.asin(abs(perpendicular_dist) / cendist_temp))
    if big.x < refcircle.x:
        if (-inBlackdot.x / iqr_tanr2c + inBlackdot.y + (refcircle.x - refcircle.y * iqr_tanr2c) / iqr_tanr2c <= 0) and (inBlackdot.x + inBlackdot.y / iqr_tanr2c - (big.x + big.y / iqr_tanr2c) <= 0):
            inblack_centerAngle = 180 - inblack_centerAngle
        elif (-inBlackdot.x / iqr_tanr2c + inBlackdot.y + (refcircle.x - refcircle.y * iqr_tanr2c) / iqr_tanr2c >= 0) and (inBlackdot.x + inBlackdot.y / iqr_tanr2c - (big.x + big.y / iqr_tanr2c) <= 0):
            inblack_centerAngle = 180 + inblack_centerAngle
        elif (-inBlackdot.x / iqr_tanr2c + inBlackdot.y + (refcircle.x - refcircle.y * iqr_tanr2c) / iqr_tanr2c >= 0) and (inBlackdot.x + inBlackdot.y / iqr_tanr2c - (big.x + big.y / iqr_tanr2c) >= 0):
            inblack_centerAngle = 360 - inblack_centerAngle
    else:
        if (-inBlackdot.x / iqr_tanr2c + inBlackdot.y + (refcircle.x - refcircle.y * iqr_tanr2c) / iqr_tanr2c >= 0) and (inBlackdot.x + inBlackdot.y / iqr_tanr2c - (big.x + big.y / iqr_tanr2c) >= 0):
            inblack_centerAngle = 180 - inblack_centerAngle
        elif (-inBlackdot.x / iqr_tanr2c + inBlackdot.y + (refcircle.x - refcircle.y * iqr_tanr2c) / iqr_tanr2c <= 0) and (inBlackdot.x + inBlackdot.y / iqr_tanr2c - (big.x + big.y / iqr_tanr2c) >= 0):
            inblack_centerAngle = 180 + inblack_centerAngle
        elif (-inBlackdot.x / iqr_tanr2c + inBlackdot.y + (refcircle.x - refcircle.y * iqr_tanr2c) / iqr_tanr2c <= 0) and (inBlackdot.x + inBlackdot.y / iqr_tanr2c - (big.x + big.y / iqr_tanr2c) <= 0):
            inblack_centerAngle = 360 - inblack_centerAngle
    return inblack_centerAngle

class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y
    def __sub__(self, other):
        return Point(self.x - other.x, self.y - other.y)
    def dot_product(self, other):
        return self.x * other.x + self.y * other.y
    def magnitude(self):
        return math.sqrt(self.x * self.x + self.y * self.y)

class Ellipse:
    def __init__(self):
        self.cendist = 0.0
        self.x = 0.0
        self.y = 0.0
        self.radius = 0.0
        self.area = 0.0
        self.a = 0.0
        self.b = 0.0
        self.angle = 0.0
        self.longAxis = 0.0
        self.smallAxis = 0.0
        self.boxangle = 0.0
        self.contour = []

def get_middle_index_string(input_string, delimiter):
    ss = input_string.split(delimiter)
    middle_string = ""
    count = 0
    for token in ss:
        middle_string = token
        if count == 1:
            return middle_string
        count += 1

    return middle_string

def radians_to_degrees(rad):
    return rad * 180.0 / math.pi

def startAngleCheck(imgDes):
    try:
        ellipses = []
        contours = []
        staticDots = []
        flag = 0 
        thresh = 20
        all_imgs = glob.glob(os.path.join(imgDes,'*.jpg'))
        for f in all_imgs:
            qrcode = f.split("/")
            qrcode = qrcode[-1]
            qrcode = qrcode.split("-")
            qrcode = qrcode[-1]
            qrcode = qrcode[:-4]
            if "R" in qrcode:
                continue
            print("QR CODE " +str(qrcode))
            img = cv2.imread(f)
            img2save = img.copy()
            t_output = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            t_output = cv2.adaptiveThreshold(t_output, 255, cv2.ADAPTIVE_THRESH_MEAN_C,cv2.THRESH_BINARY_INV, 111, 1)
            contours, _ = cv2.findContours(t_output, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
            if len(contours) <= 1:
                if len(contours) > 0:
                    contours = [] #.clear()
                t_output = None
                img = None
                print("no contours found")
                
            for i in range(len(contours)):  # iterate through each contour.
                # double a=contourArea( contours[i],false);
                if len(contours[i]) > 5 and cv2.contourArea(contours[i], False) > 20:
                    e = Ellipse()

                    box = cv2.minAreaRect(contours[i])

                    e.boxangle = box[2]

                    box = cv2.fitEllipse(contours[i])

                    if box[1][0] != 0 and box[1][1] != 0:
                        size = (int(box[1][0] * 0.5), int(box[1][1] * 0.08))

                        small_axis = box[1][0] * 0.5
                        long_axis = box[1][1] * 0.5

                        if size[0] < size[1]:
                            small_axis = box[1][0] * 0.5
                            long_axis = box[1][1] * 0.5
                        else:
                            small_axis = box[1][1] * 0.5
                            long_axis = box[1][0] * 0.5

                        e.longAxis = long_axis
                        e.smallAxis = small_axis
                        e.angle = box[2]
                        e.a = box[1][0] / 2
                        e.b = box[1][1] / 2
                        e.x = box[0][0]
                        e.y = box[0][1]
                        e.area = abs(cv2.contourArea(contours[i]))
                        e.radius = (long_axis + small_axis) / 2
                        e.contour = contours[i]

                        box_area = box[1][0] * box[1][1]
                        area_ratio = e.area / box_area

                        if 0.72 < area_ratio < 0.795:  # 0.05 to 0.07 for qr label
                            ellipses.append(e)
                            
            num_ellipses = len(ellipses)

            MF = 0.0

            ellipses.sort(key=lambda x: x.area, reverse=True)

            hierarchy = []

            # Prune circles
            count = 0
            while count < len(ellipses) - 1:
                c1 = ellipses[count]
                count2 = count + 1
                while count2 < len(ellipses):
                    c2 = ellipses[count2]
                    if abs(c1.x - c2.x) <= 10 and abs(c1.y - c2.y) <= 10 and abs(c1.radius - c2.radius) <= 10:
                        ellipses.pop(count2)
                    else:
                        count2 += 1
                count += 1

            # Find bigCircle circle in the miniIQR
            bigCircle_check = 0
            bigCircle = Ellipse()
            secondCircle = Ellipse()
            count = 0

            while count < len(ellipses) - 1:
                c1 = ellipses[count]
                count2 = count + 1
                while count2 < len(ellipses):
                    c2 = ellipses[count2]
                    ratio1 = c1.radius / c2.radius
                    distance1 = ((c1.x - c2.x)**2 + (c1.y - c2.y)**2)**0.5
                    if 1.7 < ratio1 < 2.2 and distance1 < 0.15 * c1.radius:
                        bigCircle = c1
                        secondCircle = c2
                        bigCircle_check = 1
                        break
                    count2 += 1
                if bigCircle_check == 1:
                    break
                count += 1

            if bigCircle_check == 0:
                # print(" bigCircle not found ")
                ellipses = []#.clear()
                contours = []#.clear()
                t_output = None
                img = None
                print("bigcircle not found")
            
            inBlackdot = Ellipse()
            inblack_set = 0

            for ee in ellipses:
                distn = ((secondCircle.x - ee.x) ** 2 + (secondCircle.y - ee.y) ** 2) ** 0.5
                rat = secondCircle.radius / ee.radius

                if 0.6 * secondCircle.radius < distn < 0.95 * secondCircle.radius:
                    inBlackdot = ee
                    inblack_set = 1
                    cv2.circle(img2save, (int(inBlackdot.x), int(inBlackdot.y)), int(inBlackdot.radius), (255, 0, 255), 2)

            if inblack_set == 0:
                t_output = None
                img = None
                ellipses = []#.clear()
                contours = []#.clear()
                print("inblackdot not found")

            for ref in ellipses:
                distn = ((bigCircle.x - ref.x) ** 2 + (bigCircle.y - ref.y) ** 2) ** 0.5

                if secondCircle.radius < distn < 0.95 * bigCircle.radius and ref.radius > 0.12 * secondCircle.radius:
                    ref.cendist = float(distn)
                    staticDots.append(ref)

            if len(staticDots) < 12:
                ellipses  = []#.clear()
                contours = [].clear()
                staticDots = [] #.clear()
                t_output = None
                img = None
                print("staticdot not found")
            
            # Sort staticDots by largest areas
            staticDots.sort(key=lambda x: x.area, reverse=True)
            refCircle = staticDots[0]
            cv2.circle(img2save, (int(refCircle.x), int(refCircle.y)), int(refCircle.radius), (0, 0, 255), 2)
            cv2.circle(img2save, (int(bigCircle.x), int(bigCircle.y)), int(2), (0, 0, 255), 2)
            small2inblack = staticDots[11].area / inBlackdot.area
            bigCirclestat2inblack = staticDots[1].area / inBlackdot.area

            sumLongShort = (staticDots[1].longAxis / staticDots[11].longAxis) + (staticDots[1].smallAxis / staticDots[11].smallAxis)

            areadiff = 0.0
            for i in range(1, 11):
                areadiff += staticDots[i].area / staticDots[i + 1].area

            areadev = staticDots[1].area / staticDots[11].area
            cendistdiff = staticDots[0].cendist / staticDots[11].cendist
            # print("QR Code ANGE " + str(qrcode))
            barang = calculate_angle(qrcode)#calAngle(qrcode)
            print("barang2 =", barang)
            
            # vector1 = Point(int(bigCircle.x) - int(inBlackdot.x), int(bigCircle.y) - int(inBlackdot.y))
            # vector2 = Point(int(bigCircle.x) - int(refCircle.x), int(bigCircle.y) - int(refCircle.y))
            # dot_product = vector1.dot_product(vector2)
            # magnitude1 = vector1.magnitude()
            # magnitude2 = vector2.magnitude()
            # cos_angle = dot_product / (magnitude1 * magnitude2)
            # angle_rad = math.acos(cos_angle)
            # angle_deg = math.degrees(angle_rad)
            
            angle_deg = getArtefactAngle(inBlackdot,refCircle,bigCircle)
            angdiff = abs(barang - angle_deg)
            # cv2.imwrite("saved.png",img2save)
            print ("angdiff "+str(angdiff) + " Artefact angle " + str(angle_deg))
            ellipses = [] #.clear()
            contours = []
            staticDots = [] #.clear()
            if angdiff > 1.0:
                flag = 1
        return flag
    except Exception as e:
        print("Error ",e)
        
def pdfCheck(imagePath,iqrPdfPath):
    pdfToImages(imagePath,iqrPdfPath)
    # angleFlag = getImgAngle(imagePath)
    angleFlag = startAngleCheck(imagePath)
    return angleFlag
