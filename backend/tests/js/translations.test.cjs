const test=require('node:test'),assert=require('node:assert/strict');
const {createTranslator}=require('../../app/static/translation-core.js');
test('templates translate instructions while preserving dynamic values and order',()=>{
 const t=createTranslator({
  'Photo storage on this device: {value1} / {value2} MB.':{es:'En este dispositivo: {value2} MB; usados {value1}.'},
  '{n} photos saved':{es:'{n} fotos guardadas'},
  'Project':{es:'Proyecto'}
 },'es');
 assert.equal(t('Photo storage on this device: 12.5 / 64 MB.'),'En este dispositivo: 64 MB; usados 12.5.');
 assert.equal(t('3 photos saved'),'3 fotos guardadas');
 assert.equal(t('Project'),'Proyecto');
 assert.equal(t('Entered farmer text stays unchanged'),'Entered farmer text stays unchanged');
});
test('missing language falls back to full original, and vague templates cannot capture user data',()=>{
 const t=createTranslator({'Uploading photo {value1}/{value2}: {value3}%':{en:'Uploading photo {value1}/{value2}: {value3}%'},
 '{value1}: {value2}':{es:'translated user data'}},'es');
 assert.equal(t('Uploading photo 1/2: 50%'),'Uploading photo 1/2: 50%');
 assert.equal(t('Rice: 500 kg'),'Rice: 500 kg');
});
test('explicit values are inserted as text without translating their contents',()=>{
 const t=createTranslator({'Returned by {person}':{ur:'{person} کی طرف سے واپس'}},'ur');
 assert.equal(t('Returned by {person}',{person:'Manager <name>'}),'Manager <name> کی طرف سے واپس');
});
