import pandas as pd, os
base='1_Scripts/tests/fixtures'
os.makedirs(base, exist_ok=True)
df = pd.read_csv('0_Inputs/PowerBI_Sales.csv')
df.head(5).drop(columns=['line_total']).to_csv(base+'/bad_missing_col.csv', index=False)
d=df.head(5).copy(); d.loc[0,'date']='not-a-date'; d.to_csv(base+'/bad_date.csv', index=False)
d=df.head(5).copy(); d.loc[0,'qty']=0; d.to_csv(base+'/bad_qty.csv', index=False)
d=df.head(5).copy(); d.loc[0,'receipt_key']=''; d.to_csv(base+'/bad_receipt_key.csv', index=False)
d=df.head(5).copy(); d.loc[0,'hour']=25; d.to_csv(base+'/bad_hour.csv', index=False)
open(base+'/bad_empty.csv','w').write('')
df.head(0).to_csv(base+'/bad_header_only.csv', index=False)
with open(base+'/bad_latin1.csv','wb') as f:
    f.write('date,time,receipt,receipt_key,payment,item_no,item_name,category,dish,size_code,size_meaning,qty,unit_price,line_total,hour,daypart\n'.encode('latin-1'))
    f.write('2024-01-04,8:00:00 PM,1,k1,Cash,1,Caf\xe9,Rice, Pasta & Beans,Dish,P,1,100,100,20,Evening\n'.encode('latin-1'))
print('done')