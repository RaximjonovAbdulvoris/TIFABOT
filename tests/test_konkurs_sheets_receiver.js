// Offline receiver checks; no Google account or applicant data is used.
const fs = require('fs'), vm = require('vm'), crypto = require('crypto'), assert = require('assert');
const rows = Array.from({length:100}, () => Array(5).fill(''));
const notes = Array.from({length:100}, () => ['']);
const secret = 'x'.repeat(40);
let interrupted = false;
const sheet = {
 getMaxRows:()=>100,
 getLastRow:()=>rows.reduce((last,row,i)=>row.some(v=>v!=='') ? i+1 : last,0),
 getRange:(row,col,height=1,width=1)=>({
  getDisplayValues:()=>rows.slice(row-1,row-1+height).map(r=>r.slice(col-1,col-1+width)),
  getValues:()=>rows.slice(row-1,row-1+height).map(r=>r.slice(col-1,col-1+width)),
  getNotes:()=>notes.slice(row-1,row-1+height),
  setNumberFormat:()=>{},
  setNote:value=>{notes[row-1][0]=value;},
  setValues:values=>{
   if (row>1 && interrupted) {interrupted=false; throw Error('simulated write failure');}
   values.forEach((r,i)=>r.forEach((v,j)=>{rows[row-1+i][col-1+j]=v;}));
  },
 }),
};
const sandbox = {
 PropertiesService:{getScriptProperties:()=>({getProperty:()=>secret})},
 ContentService:{MimeType:{JSON:'json'},createTextOutput:text=>({setMimeType:()=>JSON.parse(text)})},
 Utilities:{Charset:{UTF_8:'utf8'},DigestAlgorithm:{SHA_256:'sha256'},
  computeHmacSha256Signature:(text,key)=>[...crypto.createHmac('sha256',key).update(text).digest()],
  computeDigest:(_,text)=>[...crypto.createHash('sha256').update(text).digest()],
  base64Decode:text=>Buffer.from(text,'base64'),newBlob:bytes=>({getDataAsString:()=>bytes.toString('utf8')})},
 SpreadsheetApp:{openById:id=>{assert.equal(id,'13-pgBhxvLaxwuZHdh675dbdgVEzVKo3YuUD8b7FjwNc');return{getSheetByName:name=>{assert.equal(name,'Лист1');return sheet;}};},flush:()=>{}},
 LockService:{getScriptLock:()=>({waitLock:()=>{},releaseLock:()=>{}})},
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync('integrations/konkurs_sheets.gs','utf8'),sandbox);
function send(payload, key=secret) {
 const timestamp=String(Math.floor(Date.now()/1000));
 const encoded=Buffer.from(JSON.stringify(payload)).toString('base64');
 const signature=crypto.createHmac('sha256',key).update(timestamp+'.'+encoded).digest('hex');
 const contents=JSON.stringify({timestamp,payload:encoded,signature});
 return sandbox.doPost({postData:{contents,length:contents.length}});
}
const payload={code:'TF-000001',kind:'konkurs',fields:{name:'Test',phone:'998901234567',orders:'50',date:'08.12.2026'}};
assert.equal(send(payload,'wrong').ok,false);
assert.equal(send({...payload,kind:'brand'}).ok,false);
assert.equal(send(payload).ok,true);
assert.equal(send(payload).duplicate,true);
assert.equal(sheet.getLastRow(),2);
assert.equal(send({...payload,fields:{...payload.fields,name:'Changed'}}).ok,false);
const next={...payload,code:'TF-000002'};
interrupted=true;
assert.equal(send(next).ok,false);
assert.equal(send(next).ok,true);
assert.equal(sheet.getLastRow(),3);
assert.equal(send({...payload,code:'TF-000003',fields:{...payload.fields,date:'31.02.2026'}}).ok,false);
console.log('Contest receiver: authentication, route, duplicate and interrupted retry checks passed.');
