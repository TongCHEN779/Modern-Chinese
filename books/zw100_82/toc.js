(function(){var D=[["l","p01.html","作者自述"],["l","p02.html","一 暑去寒来春复秋"],["l","p03.html","二 野草闲花满地愁"],["l","p04.html","三 力拔山兮气盖世"],["l","p05.html","四 猛抬头 见碧落 月色清明"],["l","p06.html","五 自古道兵胜负乃是常情"],["l","p07.html","六 夕阳西下水东流"],["l","p08.html","七 汉兵已略地 四面楚歌声"],["l","p09.html","八 君王意气尽 贱妾何聊生"],["l","p10.html","九 八千子弟俱散尽"],["l","p11.html","十 虞兮虞兮奈若何"],["l","p12.html","附录 《霸王别姬》唱词"],["l","p13.html","血腥爱情的塑造者——专访香港神秘女作家李碧华"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
