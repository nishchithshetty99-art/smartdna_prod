from typing import List
from math import sqrt
import cv2
import sys
import numpy as np
import math
import os,glob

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
                sys.exit()
                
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
                sys.exit()
            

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
                sys.exit()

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
                sys.exit()
            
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
            print("QR Code ANGE " + str(qrcode))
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
            cv2.imwrite("saved.png",img2save)

            print ("angdiff "+str(angdiff) + " Artefact angle " + str(angle_deg))
            ellipses = [] #.clear()
            contours = []
            staticDots = [] #.clear()
    except Exception as e:
        print("Error ",e)

def calculate_angle(hexval):
    s_text = hexval
    s_asc = ''.join(str(ord(char)) for char in s_text)

    r_string = s_asc[-4:]
    l_string = s_asc[:4]
    final_string = r_string + l_string
    print(f"H -> {final_string}")

    int_val = int(final_string)
    angle = abs(int_val) % 360
    print(angle)
    return angle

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

def Xmod(Number, Divisor):
    num = abs(Number)
    div = abs(Divisor)
    xmod = num - (int(num / div) * div)
    return xmod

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

path ="/home/ubuntu/smartdna/smartdna_prod3/smartDNA/iqrGeneration/lrq863aqdia67twu74w/pdfImages"
startAngleCheck(path)