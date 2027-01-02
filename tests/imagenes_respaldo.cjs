// Simula un fallo antes de iniciar site.js y errores sucesivos sin tocar la red.
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const js = fs.readFileSync(__dirname+'/../dist/assets/site.js','utf8').split('})();')[0]+'})();';
let onerror, source, variant=true;
const img = {
 tagName:'IMG',complete:true,naturalWidth:0,src:'https://cicentro.com.co/assets/test.webp',
 currentSrc:'https://cicentro.com.co/assets/variantes/photo.avif',
 dataset:{jpeg:'/assets/variantes/photo.jpg'},
 closest(){return {querySelector(){return source}}},
 getAttribute(){return '/assets/test.webp'},
 hasAttribute(){return variant},
 removeAttribute(){variant=false}
};
source={remove(){source=null}};
vm.runInNewContext(js,{document:{
 addEventListener(n,f,c){assert.equal(n,'error');assert.equal(c,true);onerror=f},
 querySelectorAll(){return [img]}
}});
assert.equal(source,null);
assert.equal(variant,true);
img.currentSrc='https://cicentro.com.co/assets/variantes/photo.webp';
onerror({target:img});
assert.equal(variant,false);
assert.ok(img.src.endsWith('test.webp'));
img.currentSrc=img.src;
onerror({target:img});
assert.equal(img.src,'/assets/variantes/photo.jpg');
assert.equal(img.dataset.jpeg,undefined);
onerror({target:img});
assert.equal(img.src,'/assets/variantes/photo.jpg');
console.log('AVIF → WebP adaptable → WebP original → JPEG sin reintentos infinitos');
