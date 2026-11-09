/* Read-only EXIF preview. Server-side decoding and site checks remain authoritative. */
(function(root){
  function inspectBytes(bytes,mime){
    try{
      const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
      const text=(at,length)=>String.fromCharCode(...bytes.slice(at,at+length));
      let tiff=null,end=bytes.length;
      if(mime==='image/jpeg'){
        let pos=2;
        while(pos+4<=bytes.length){
          if(bytes[pos++]!==255)throw Error('Invalid JPEG marker');
          while(bytes[pos]===255)pos++;
          const marker=bytes[pos++];if(marker===218||marker===217)break;
          if(marker===1||(marker>=208&&marker<=215))continue;
          const length=view.getUint16(pos);if(length<2||pos+length>bytes.length)throw Error('Truncated JPEG');
          if(marker===225&&text(pos+2,6)==='Exif\0\0'){tiff=pos+8;end=pos+length;break;}
          pos+=length;
        }
      }else if(mime==='image/png'){
        for(let pos=8;pos+12<=bytes.length;){const size=view.getUint32(pos);if(pos+12+size>bytes.length)throw Error('Truncated PNG');if(text(pos+4,4)==='eXIf'){tiff=pos+8;end=tiff+size;break;}pos+=12+size;}
      }else if(mime==='image/webp'){
        for(let pos=12;pos+8<=bytes.length;){const size=view.getUint32(pos+4,true);if(pos+8+size>bytes.length)throw Error('Truncated WebP');if(text(pos,4)==='EXIF'){tiff=pos+8;end=tiff+size;if(text(tiff,6)==='Exif\0\0')tiff+=6;break;}pos+=8+size+(size%2);}
      }else return {status:'unreadable'};
      if(tiff===null)return {status:'missing'};
      const check=(offset,length)=>{if(!Number.isSafeInteger(offset)||offset<0||tiff+offset+length>end)throw Error('Invalid EXIF offset');};
      check(0,8);const order=text(tiff,2);if(!['II','MM'].includes(order))throw Error('Invalid TIFF byte order');const little=order==='II';
      const u16=offset=>{check(offset,2);return view.getUint16(tiff+offset,little);};
      const u32=offset=>{check(offset,4);return view.getUint32(tiff+offset,little);};
      if(u16(2)!==42)throw Error('Invalid TIFF header');
      function entries(offset){const count=u16(offset);if(count>512)throw Error('Too many EXIF tags');check(offset+2,count*12);return Array.from({length:count},(_,index)=>offset+2+index*12);}
      const pointer=entries(u32(4)).find(offset=>u16(offset)===34853);
      if(pointer===undefined)return {status:'missing'};
      const gps=new Map(entries(u32(pointer+8)).map(offset=>[u16(offset),offset]));
      if(![1,2,3,4].every(tag=>gps.has(tag)))return {status:'unreadable'};
      function reference(tag){const entry=gps.get(tag);if(u16(entry+2)!==2||u32(entry+4)<1||u32(entry+4)>4)throw Error('Invalid GPS ref');return text(tiff+entry+8,1);}
      function degrees(tag){const entry=gps.get(tag);if(u16(entry+2)!==5||u32(entry+4)!==3)throw Error('Invalid GPS value');const offset=u32(entry+8);check(offset,24);const parts=[0,8,16].map(delta=>{const denominator=u32(offset+delta+4);if(!denominator)throw Error('Invalid GPS rational');return u32(offset+delta)/denominator;});if(parts[1]>=60||parts[2]>=60)throw Error('Invalid GPS minutes');return parts[0]+parts[1]/60+parts[2]/3600;}
      const ns=reference(1),ew=reference(3);if(!['N','S'].includes(ns)||!['E','W'].includes(ew))throw Error('Invalid GPS direction');
      const latitude=degrees(2)*(ns==='S'?-1:1),longitude=degrees(4)*(ew==='W'?-1:1);
      if(!Number.isFinite(latitude)||!Number.isFinite(longitude)||Math.abs(latitude)>90||Math.abs(longitude)>180)throw Error('GPS out of range');
      return {status:'available',latitude,longitude};
    }catch(_){return {status:'unreadable'};}
  }
  const previews=new WeakMap();
  function inspect(photo){
    if(previews.has(photo))return previews.get(photo);
    let result;try{result=inspectBytes(Uint8Array.from(atob(photo.base64),char=>char.charCodeAt(0)),photo.content_type);}catch(_){result={status:'unreadable'};}
    previews.set(photo,result);return result;
  }
  root.FieldMRVPhotoInfo={inspect,inspectBytes};
  if(typeof module!=='undefined'&&module.exports)module.exports={inspectBytes};
})(globalThis);
