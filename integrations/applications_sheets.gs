// Deploy this separate web app as yourself, accessible to Anyone.
// Set private Script property SHEETS_SECRET to the same secret as on the VPS.
const KONKURS_ID = '13-pgBhxvLaxwuZHdh675dbdgVEzVKo3YuUD8b7FjwNc';
const KONKURS_TAB = 'Лист1';
const HEADERS = ['Ariza kodi', 'Ism-familiya', 'Telefon', 'Buyurtmalar soni', 'Sana'];
function reply(data) {
  return ContentService.createTextOutput(JSON.stringify(data)).setMimeType(ContentService.MimeType.JSON);
}
function hex(bytes) {
  return bytes.map(b => ('0' + ((b + 256) % 256).toString(16)).slice(-2)).join('');
}
function safeText(value) { return /^[=+@\-\t\r]/.test(value) ? "'" + value : value; }
function doPost(e) {
  try {
    const secret = PropertiesService.getScriptProperties().getProperty('SHEETS_SECRET');
    if (!secret || secret.length < 32 || !e || !e.postData || e.postData.length > 12000) return reply({ok:false});
    const request = JSON.parse(e.postData.contents);
    if (!/^\d{10,11}$/.test(String(request.timestamp)) || Math.abs(Date.now()/1000 - Number(request.timestamp)) > 300 ||
        typeof request.payload !== 'string' || typeof request.signature !== 'string') return reply({ok:false});
    const signature = hex(Utilities.computeHmacSha256Signature(String(request.timestamp)+'.'+request.payload, secret, Utilities.Charset.UTF_8));
    let diff = signature.length ^ request.signature.length;
    for (let i=0; i<signature.length; i++) diff |= signature.charCodeAt(i) ^ (request.signature.charCodeAt(i) || 0);
    if (diff !== 0) return reply({ok:false});
    const payload = JSON.parse(Utilities.newBlob(Utilities.base64Decode(request.payload)).getDataAsString('UTF-8'));
    if (payload.kind === 'spectre') return writeSpectre(payload);
    const fields = payload.fields;
    if (payload.kind !== 'konkurs' || !/^TF-\d{6,}$/.test(payload.code) || !fields ||
        ['name','phone','orders','date'].some(k => typeof fields[k] !== 'string' || !fields[k].trim() || fields[k].length > 500) ||
        !/^998\d{9}$/.test(fields.phone) || fields.orders !== '50' || !/^\d{2}\.\d{2}\.\d{4}$/.test(fields.date)) return reply({ok:false});
    const parts = fields.date.split('.').map(Number);
    const date = new Date(Date.UTC(parts[2], parts[1]-1, parts[0]));
    if (date.getUTCFullYear() !== parts[2] || date.getUTCMonth()+1 !== parts[1] || date.getUTCDate() !== parts[0]) return reply({ok:false});
    const lock = LockService.getScriptLock();
    lock.waitLock(15000);
    try {
      const sheet = SpreadsheetApp.openById(KONKURS_ID).getSheetByName(KONKURS_TAB);
      if (!sheet) return reply({ok:false});
      const header = sheet.getRange(1,1,1,5);
      const currentHeaders = header.getDisplayValues()[0];
      if (sheet.getLastRow() === 0 && currentHeaders.every(v => v === '')) header.setValues([HEADERS]);
      else if (currentHeaders.some((v,i) => v !== HEADERS[i])) return reply({ok:false});
      const marker = 'TIFABOT:konkurs:' + payload.code;
      const fingerprint = hex(Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, JSON.stringify(payload), Utilities.Charset.UTF_8));
      const notes = sheet.getRange(1,1,sheet.getMaxRows(),1).getNotes();
      let reserved = 0, edge = 1, saved = null;
      for (let i=0; i<notes.length; i++) {
        if (notes[i][0].startsWith('TIFABOT:konkurs:')) edge = i+1;
        const lines = notes[i][0].split('\n');
        if (lines[0] === marker) { reserved=i+1; saved=lines; }
      }
      if (saved && saved[1] !== fingerprint) return reply({ok:false});
      if (saved && saved[2] === 'DONE') return reply({ok:true,code:payload.code,duplicate:true});
      const row = reserved || Math.max(sheet.getLastRow(),edge)+1;
      if (row > sheet.getMaxRows()) sheet.insertRowsAfter(sheet.getMaxRows(),row-sheet.getMaxRows());
      const values = [payload.code,fields.name,fields.phone,fields.orders,fields.date];
      const range = sheet.getRange(row,1,1,5);
      if (reserved && range.getValues()[0].some((v,i) => v !== '' && String(v).replace(/^'/,'') !== values[i])) return reply({ok:false});
      const first = sheet.getRange(row,1);
      first.setNote(marker+'\n'+fingerprint+'\nPENDING');
      SpreadsheetApp.flush();
      range.setNumberFormat('@');
      range.setValues([values.map(safeText)]);
      SpreadsheetApp.flush();
      first.setNote(marker+'\n'+fingerprint+'\nDONE');
      SpreadsheetApp.flush();
      return reply({ok:true,code:payload.code});
    } finally { lock.releaseLock(); }
  } catch (error) { return reply({ok:false}); }
}

// Append to the existing signed contest receiver, then dispatch signed Spectre
// payloads with: if (payload.kind === 'spectre') return writeSpectre(payload);
function writeSpectre(payload) {
  const fields = payload.fields;
  if (!/^TF-\d{6,}$/.test(payload.code) || !fields ||
      ['name','phone','model','year','color','plate'].some(k => typeof fields[k] !== 'string' || !fields[k].trim() || fields[k].length > 500) ||
      !/^\+?998\d{9}$/.test(fields.phone) || !/^[A-Z0-9]{5,10}$/.test(fields.plate)) return reply({ok:false,reason:'spectre_fields'});
  const date = new Date(payload.created_at);
  if (isNaN(date.getTime())) return reply({ok:false,reason:'spectre_date'});
  const lock = LockService.getScriptLock();
  lock.waitLock(15000);
  try {
    const sheet = SpreadsheetApp.openById('1Uy6M57DMznMhFAobfZPvOwyw60z-5M_68k0GWyb-buI').getSheetByName('Лист1');
    if (!sheet) return reply({ok:false,reason:'spectre_tab'});
    const expected = ['KUN/OY/YIL','ISM FAMILYA','TELEFON NO`MER','MOSHINA','DAVLAT RAQAMI'];
    if (sheet.getRange(1,2,1,5).getDisplayValues()[0].some((v,i)=>v.trim() !== expected[i])) return reply({ok:false,reason:'spectre_headers'});
    const marker = 'TIFABOT:spectre:' + payload.code;
    const fingerprint = hex(Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, JSON.stringify(payload), Utilities.Charset.UTF_8));
    const notes = sheet.getRange(1,1,sheet.getMaxRows(),1).getNotes();
    let reserved=0,edge=1,saved=null;
    for (let i=0;i<notes.length;i++) {
      if (notes[i][0].startsWith('TIFABOT:')) edge=i+1;
      const lines=notes[i][0].split('\n');
      if (lines[0] === marker) {reserved=i+1;saved=lines;}
    }
    if (saved && saved[1] !== fingerprint) return reply({ok:false,reason:'spectre_conflict'});
    if (saved && saved[2] === 'DONE') return reply({ok:true,code:payload.code,duplicate:true});
    const row=reserved || Math.max(sheet.getLastRow(),edge)+1;
    if (row>sheet.getMaxRows()) sheet.insertRowsAfter(sheet.getMaxRows(),row-sheet.getMaxRows());
    const range=sheet.getRange(row,1,1,6);
    const current=range.getValues()[0];
    const prior=sheet.getRange(2,1,Math.max(1,row-2),1).getValues();
    const number=reserved && current[0] !== '' ? String(current[0]) : String(prior.reduce((max,r)=>Math.max(max,Number(r[0])||0),0)+1);
    const values=[number,Utilities.formatDate(date,'Asia/Tashkent','dd,MM,yyyy'),fields.name,fields.phone.replace(/\D/g,''),fields.model,fields.plate];
    if (reserved && current.some((v,i)=>v !== '' && String(v).replace(/^'/,'') !== values[i])) return reply({ok:false,reason:'spectre_row_changed'});
    const first=sheet.getRange(row,1);
    first.setNote(marker+'\n'+fingerprint+'\nPENDING');
    SpreadsheetApp.flush();
    range.setNumberFormat('@');
    range.setValues([values.map(safeText)]);
    SpreadsheetApp.flush();
    first.setNote(marker+'\n'+fingerprint+'\nDONE');
    SpreadsheetApp.flush();
    return reply({ok:true,code:payload.code});
  } finally {lock.releaseLock();}
}
