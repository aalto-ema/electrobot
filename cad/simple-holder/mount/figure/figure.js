export const figure = {width:180, height:74, name:'washer-mount', format:'journal', mode:'design'};
export default function draw(F,L) {
  const g=F.root, ink='#182f41', grey='#496273', light='#d2dee4', bg='#eef3f6',
    body='#ded7f1', purple='#614993', glue='#207969', white='#ffffff',
    cu='#f7b258', brown='#9a420e', solder='#c8d4de', blue='#305685';
  const label=(x,y,s,o={})=>L.text(g,x,y,s,{size:7,color:ink,...o});
  const mid=(x,y,s,color=ink)=>label(x,y,s,{anchor:'middle',color,weight:'bold'});
  const circ=(x,y,r,fill,stroke,width=.7)=>L.circle(g,x,y,r,{fill,stroke,width});
  const line=(pts,stroke=grey,width=.6)=>L.polyline(g,pts,{stroke,width});
  const box=(x,y,w,h,fill,stroke)=>L.rect(g,x,y,w,h,{fill,stroke,width:.65});
  const lead=(x,y,s,points,color=grey)=>{
    label(x,y,s,{color,weight:550});
    line(points,color,.5);
    circ(...points.at(-1),1,color);
  };
  function title(x,end,n,s) {
    label(x,16,n,{size:8,weight:'bold',color:grey,role:'panel'});
    label(x+12,16,s,{size:8,weight:'bold'});
    line([[x,24],[end,24]],light);
  }
  title(10,151,'a','Washer back');
  title(164,342,'b','Joint in section');
  title(355,500,'c','Exposed contact face');
  const ring=(x,y,s,inside)=>{
    circ(x,y,7*s,cu,brown);
    circ(x,y,4*s,inside,brown);
  };
  ring(80,98,7,white);
  for(const a of [-60,60,180]) {
    const t=a*Math.PI/180;
    circ(80+38.5*Math.cos(t),98+38.5*Math.sin(t),3.6,'#89d4c2',glue);
  }
  circ(118.5,98,6,solder,grey);
  circ(118.5,98,2.4,blue,ink);
  lead(12,38,'Three small epoxy dots',[[94,36],[99.25,36],[99.25,64.7]],glue);
  lead(15,157,'Solder here',[[133,155],[143,155],[143,118],[122,101]],brown);
  mid(80,178,'Join the lead off the print.');
  label(57,157,'5.5 mm from centre',{color:brown});
  // Axial section, 9 points per mm. The cut ends inside the lower pilot.
  const X=r=>253+9*r, Y=z=>78+9*z;
  const section=pts=>L.polygon(g,pts.map(([r,z])=>[X(r),Y(z)]),{fill:body,stroke:purple,width:.7});
  section([[-9,6.6],[-9,.5],[-8.5,0],[-3.1,0],[-3.1,6.6]]);
  section([[3.1,6.6],[3.1,0],[4,0],[4,1.5],[4.6,1.5],[4.6,6.6]]);
  section([[6.4,6.6],[6.4,1.5],[7,1.5],[7,0],[8.5,0],[9,.5],[9,6.6]]);
  for(const r of [-7,4]) box(X(r),Y(-1),27,9,cu,brown);
  box(X(5.3),Y(.1),3.6,20,cu,brown);
  box(X(4.95),Y(1.13),9.9,69,blue,ink);
  L.path(g,'M 292 78 L 313 78 Q 310 87 302.5 87 Q 295 87 292 78 Z',{fill:solder,stroke:grey,width:.6});
  lead(169,43,'1 mm copper',[[195,48],[206,60],[206,73]],brown);
  lead(273,43,'Solder recess',[[320,48],[339,67],[339,88],[321,88],[306,82]]);
  lead(186,154,'1.8 mm passage',[[245,152],[272,152],[295.7,126]],purple);
  mid(253,178,'Pull the wire through gently.');
  circ(427,98,54,'#f2eefb',purple);
  circ(427,98,51,body,purple);
  ring(427,98,6,body);
  circ(427,98,18.6,white,purple);
  mid(427,96,'6.2 mm',purple);
  mid(427,105,'bore',purple);
  lead(358,38,'1.5 mm flat rim',[[412,36],[425,36],[438,53]],purple);
  mid(427,178,'Keep this face clean and flat.');
  box(10,187,490,17,bg,light);
  label(16,198,'Dry fit',{weight:'bold',color:purple});
  label(81,198,'Washer dimensions in mm',{color:grey});
  label(493,198,'8 inner diameter     /     14 outer diameter     /     1 thick',{color:brown,anchor:'end',weight:'bold'});
}
