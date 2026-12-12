export const figure = {width:180, height:113, name:'holder-contact', format:'journal', mode:'design'};
export default function draw(F,L){
  const root=F.root, ink='#182f41', grey='#496273', light='#d2dee4', bg='#eef3f6',
    body='#ded7f1', purple='#614993', cup='#c4e6df', green='#17695e',
    cu='#f7b258', brown='#9a420e', rail='#b95512', dark='#763005', white='#ffffff';
  const label=(x,y,s,o={})=>L.text(root,x,y,s,{size:7,color:ink,...o});
  const line=(a,b,c=grey,w=.55,dash)=>L.line(root,a,b,{stroke:c,width:w,dash});
  const poly=(ps,fill,stroke,width=.72)=>L.polygon(root,ps,{fill,stroke,width});
  const rect=(x,y,w,h,fill,stroke,width=.6,r=0)=>L.rect(root,x,y,w,h,{fill,stroke,width,r});
  const circ=(x,y,r,fill,stroke,w=.7)=>L.circle(root,x,y,r,{fill,stroke,width:w});
  function lead(x,y,str,route,col=grey,anchor='start'){
    label(x,y,str,{anchor,color:col,weight:550});
    L.polyline(root,route,{stroke:col,width:.5});
    circ(...route.at(-1),1.05,col);
  }
  const cap=(x,y,name,num)=>{
    label(x,y,num,{size:8,weight:'bold',color:grey,role:'panel'});
    label(x+12,y,name,{size:8,weight:'bold'});
  };
  cap(12,17,'Seated holder','a');
  cap(291,17,'Cup from above','b');
  line([12,25],[275,25],light);line([291,25],[498,25],light);
  line([282,10],[282,290],light);
  const x=143, s=5, z=240, X=a=>x+a*s,Y=a=>z-a*s;
  const box=(l,t,w,h,fill,stroke,width=.6)=>rect(X(l),Y(t),s*w,s*h,fill,stroke,width);
  const part=(points,sign,fill,stroke)=>poly(points.map(([r,a])=>[X(r*sign),Y(a)]),fill,stroke);
  // Z in the insert coordinate system. The plastic sleeve base is at 5.4 mm.
  for(const sign of [-1,1]){
    part([[17.2,-1.7],[17.2,11.6],[18.5,11.6],[18.5,-1.7],[18.5,-5.7],[4.3,-5.7],[4.3,-1.7]],sign,bg,'#8499a8');
    part([[4,0],[17,0],[17,11.6],[18,11.6],[18,13.6],[10.7,13.6],[9.3,12.2],[9.3,4],[6.2,4],[6.2,3.4],[4.8,3.4],[4.8,4],[4,4]],sign,cup,green);
    part([[3.1,5.4],[8.5,5.4],[9,5.9],[9,15.4],[13,15.4],[13,16.4],[11,18.4],[11,29.4],[3.1,29.4]],sign,body,purple);
    part([[4,4.4],[7,4.4],[7,5.4],[4,5.4]],sign,cu,brown);
    circ(X(sign*5.5),Y(3.9),2.5,rail,dark,.55);
  }
  box(-3,29.4,6,37.7,'#465768',ink);
  for(const yy of [273,277])line([X(-3.2),yy+2],[X(3.2),yy-2],white,1.1);
  box(-.95,38.2,1.9,8.8,'#d7ad64','#89531d');
  box(-1.68,39.3,3.36,5.5,cu,brown);
  box(-.95,38.2,1.9,4.4,'#ffe0a2','#89531d',.5);
  box(-11,25.9,7.9,4,'#f9f8ff',purple);
  box(-9,25.9,6,4,'#fbfcff','#44386d');
  for(let i=0;i<7;i++)line([X(-8.8+i*.77),Y(25.86)],[X(-8.25+i*.77),Y(21.94)],'#9b91bd',.48);
  box(-9,24.3,.8,.8,body,purple,.4);
  box(4.6,29.4,1.8,24,white,purple,.45);
  box(4,6.9,3,1.5,white,purple,.45);
  const d='M '+X(1.68)+' '+Y(36.8)+' Q '+X(5.5)+' '+Y(36.8)+' '+X(5.5)+' '+Y(33.1)+' V '+Y(5.8);
  L.path(root,d,{stroke:brown,width:3.7,cap:'round'});
  L.path(root,d,{stroke:cu,width:2.1,cap:'round'});
  circ(X(5.5),Y(5.91),2.5,brown);
  F.anchor('above',root,81,49);F.anchor('seating',root,81,82);
  F.relate('above','seating','motion');
  L.connect(F,'above','seating',{stroke:purple,width:1,head:5,headWidth:4});
  label(73,67,'Insertion',{anchor:'end',color:purple,weight:'bold'});
  lead(186,47,'Socket',[[182,45],[166,45],[151,49]],brown);
  lead(115,80,'Top pin',[[118,78],[128,78],[141,80]],grey,'end');
  lead(211,83,'Internal lead',[[207,81],[182,81],[170.5,91]],brown);
  lead(12,111,'Nylon screw',[[56,109],[81,109],[106,120.5]],purple);
  lead(206,133,'One-piece sleeve',[[203,131],[188,131],[184,137]],purple);
  lead(12,158,'1.8 mm gap',[[54,156],[64,156],[73,167.5],[84,167.5]],grey);
  lead(10,198,'Insert cup',[[46,196],[72,196],[83,201]],green);
  lead(242,195,'Copper',[[239,197],[195,197],[176,215.5]],brown);
  label(242,204,'washer',{color:brown,weight:550});
  lead(10,257,'Cap',[[28,255],[66,255],[77,259]],grey);
  lead(242,250,'8 mm',[[239,253],[199,253],[161,235]],grey);
  label(242,259,'opening',{color:grey,weight:550});
  lead(179,283,'6 mm body',[[175,281],[149,281]],grey);
  label(12,282,'Section A–A',{weight:'bold'});
  // Plan in local wire coordinates. The cup is clocked in the cap to clear its cable exit.
  const a=393,b=147,k=4.57,U=n=>a+k*n,V=n=>b-k*n;
  const disk=(r,fill,stroke,w)=>circ(a,b,k*r,fill,stroke,w);
  disk(18,cup,green,.88);disk(17,'none','#70b0a1',.5);
  disk(10.7,'#a5d9cd',green,.52);disk(9.3,'#ecf8f5',green,.65);
  disk(4,white,green,.73);
  const u='M '+U(-5.5)+' '+V(-7.5)+' V '+V(6)+' A '+(k*5.5)+' '+(k*5.5)+' 0 0 1 '+U(5.5)+' '+V(6)+' V '+V(-19.1);
  rect(U(4.2),V(-9),k*2.6,k*9.1,white,green,.5);
  L.path(root,u,{stroke:'#fffefa',width:k*1.4,cap:'round'});
  L.path(root,u,{stroke:dark,width:k,cap:'round'});
  L.path(root,u,{stroke:'#db7b32',width:k-.95,cap:'round'});
  rect(U(4.57),V(-11),k*1.86,k*11,'#4e6377',ink,.6,1);
  circ(a,b,5.5*k,'none',cu,k*3).setAttribute('stroke-opacity','.42');
  for(const r of [4,7])L.circle(root,a,b,r*k,{fill:'none',stroke:brown,width:.7,dash:[2.3,1.6]});
  for(const side of [-1,1]){
    const q=U(side*5.5);
    rect(q-k/2,V(3.8),k,k*7.6,rail,dark,.6,1);
    line([q,V(3.52)],[q,V(-3.52)],'#fff0d9',.85);
  }
  for(const [x0,x1] of [[297,350],[436,489]]){
    line([x0,b],[x1,b],grey,.65,[4,2,1,2]);
  }
  label(294,b+2.3,'A',{anchor:'end',weight:'bold'});
  label(492,b+2.3,'A',{weight:'bold'});
  lead(295,48,'Fixed wire',[[332,46],[355,46],[387,95.7]],brown);
  lead(492,48,'Washer footprint',[[445,52],[432,61],[405,117.5]],brown,'end');
  lead(295,234,'Short end',[[331,232],[346,232],[367.86,181.27]],brown);
  lead(455,252,'To WE',[[451,250],[427,250],[418.1,243]],ink);
  label(394,272,'Two contact zones',{anchor:'middle',weight:'bold',color:brown});
  label(394,284,'Wire centres 11 mm apart',{anchor:'middle',color:grey});
  line([12,295],[498,295],light);
  label(12,309,'Dry-fit proposal',{weight:'bold'});
  label(113,309,'One sleeve per electrode',{color:purple});
  label(250,309,'One cup per cell',{color:green});
  label(495,309,'1 mm wire   /   0.4 mm above floor',{anchor:'end',color:brown});
}
