const vm=require('node:vm'),assert=require('node:assert/strict'),fs=require('node:fs');
for(const file of ['estable/Codigo.gs','Codigo.gs']){
 const ctx=vm.createContext({Utilities:{formatDate:()=>today}});
 vm.runInContext(fs.readFileSync(__dirname+'/../pqrs/'+file,'utf8'),ctx);
 const id='CIC-20270101-123456AB',cells={1:id,2:'2027-01-01 23:58:00',16:'Recibida',20:'2027-01-16'};
 let today='2027-01-01';
 ctx.hoja_=()=>({getMaxColumns:()=>26,getLastRow:()=>2,getRange:(r,c)=>({getValue:()=>cells[c],createTextFinder:x=>({matchEntireCell:b=>({findNext:()=>b&&x===id?{getRow:()=>2}:null})})})});
 const check=()=>ctx.radicar({accion:'seguimiento',radicado:id.toLowerCase()}).estado;
 assert.equal(check().dias,15);assert.equal(check().nombre,'Recibida');
 for(const [d,n] of [[2,14],[15,1],[16,0],[17,-1]]){today='2027-01-'+String(d).padStart(2,'0');assert.equal(check().dias,n)}
 cells[16]='En gestión';cells[20]='2027-01-19';assert.equal(check().dias,2);assert.equal(check().nombre,'En gestión');
 cells[16]='Resuelto';assert.equal(check().nombre,'Resuelto');
 assert.equal(check().cierre,'');cells[22]='2027-01-05 08:15:12';assert.equal(check().cierre,cells[22]);
 cells[16]='privado';assert.equal(check(),undefined);
 assert.equal(ctx.radicar({accion:'seguimiento',radicado:'CIC-20270101-123456AA'}).estado,'ausente');
 console.log(file,'OK')
}
