const test=require('node:test'),assert=require('node:assert/strict');
const {inspectBytes}=require('../../app/static/photo-info.js');
function tiff(little=true){
 const bytes=new Uint8Array(128),v=new DataView(bytes.buffer);bytes.set(little?[73,73]:[77,77]);
 const u16=(at,n)=>v.setUint16(at,n,little),u32=(at,n)=>v.setUint32(at,n,little);
 u16(2,42);u32(4,8);u16(8,1);u16(10,34853);u16(12,4);u32(14,1);u32(18,26);
 u16(26,4);
 for(const [pos,tag,type,count,value] of [[28,1,2,2,78],[40,2,5,3,80],[52,3,2,2,69],[64,4,5,3,104]]){u16(pos,tag);u16(pos+2,type);u32(pos+4,count);if(type===2)bytes[pos+8]=value;else u32(pos+8,value);}
 for(const [offset,parts] of [[80,[22,1,34,1,21,1]],[104,[88,1,21,1,50,1]]])parts.forEach((part,i)=>u32(offset+i*4,part));
 return bytes;
}
function jpeg(data){const result=new Uint8Array(data.length+12);result.set([255,216,255,225]);new DataView(result.buffer).setUint16(4,data.length+8);result.set([69,120,105,102,0,0],6);result.set(data,12);return result;}
test('JPEG EXIF coordinates are read without changing original bytes, in both byte orders',()=>{
 for(const little of [true,false]){const bytes=jpeg(tiff(little)),original=bytes.slice(),info=inspectBytes(bytes,'image/jpeg');assert.equal(info.status,'available');assert(Math.abs(info.latitude-22.5725)<0.00001);assert(Math.abs(info.longitude-88.3638889)<0.00001);assert.deepEqual(bytes,original);}
});
test('PNG and WebP EXIF previews use the original TIFF coordinates',()=>{
 const data=tiff(),png=new Uint8Array(data.length+20);png.set([137,80,78,71,13,10,26,10]);new DataView(png.buffer).setUint32(8,data.length);png.set([101,88,73,102],12);png.set(data,16);assert.equal(inspectBytes(png,'image/png').status,'available');
 const webp=new Uint8Array(data.length+20);webp.set([82,73,70,70],0);webp.set([87,69,66,80,69,88,73,70],8);new DataView(webp.buffer).setUint32(16,data.length,true);webp.set(data,20);assert.equal(inspectBytes(webp,'image/webp').status,'available');
});
test('missing GPS is distinct from corrupt metadata and zero coordinates are allowed',()=>{
 assert.equal(inspectBytes(new Uint8Array([255,216,255,218]),'image/jpeg').status,'missing');
 const data=tiff();new DataView(data.buffer).setUint32(18,999999,true);assert.equal(inspectBytes(jpeg(data),'image/jpeg').status,'unreadable');
 const zero=tiff();for(const offset of [80,88,96,104,112,120])new DataView(zero.buffer).setUint32(offset,0,true);
 assert.deepEqual(inspectBytes(jpeg(zero),'image/jpeg'),{status:'available',latitude:0,longitude:0});
});
