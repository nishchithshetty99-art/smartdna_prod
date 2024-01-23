import mysql.connector

db_name ='smartdna_prod3db'
destination = '/home/ubuntu/Transition.txt'

mydb = mysql.connector.connect(
  host="localhost",
  user="root",
  password="Linksmartdna@3",
  database=db_name
)

mycursor = mydb.cursor()

sql_query = "INSERT INTO core_ntl_transition (qr_value,sequence_number,reel_id) VALUES (%s,%s,%s)"

with open(destination) as myFile:
    for line in myFile:
        value = line.split(',')
    
        
        sequence_number = value[0].strip()
        qr_value = value[1].strip()
        reel_id = value[2].strip()
         
        sql_values = (qr_value,sequence_number,reel_id)
        try:
          mycursor.execute(sql_query,sql_values)
          mydb.commit()
          print (value[0])
        except Exception as e:
          print("Error Occured ",e)  
           
