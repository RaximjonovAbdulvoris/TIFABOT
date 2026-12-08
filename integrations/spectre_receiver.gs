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
