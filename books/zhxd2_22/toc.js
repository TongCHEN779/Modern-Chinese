(function(){var D=[["l","p01.html","第一章 绪言"],["l","p02.html","第二章 外人对于道教史之分期"],["l","p03.html","第三章 诸书所述道教之起源"],["l","p04.html","第四章 道之名义与其演变"],["l","p05.html","第五章 道教以前之信仰"],["l","p06.html","第六章 道教之形成"],["l","p07.html","第七章 道教之神"],["l","p08.html","第八章 道教之方术"],["l","p09.html","第九章 道教之修养"],["l","p10.html","第十章 道教之规律"],["l","p11.html","第十一章 道佛二教之互相利用"],["l","p12.html","第十二章 道佛二教之相排"],["l","p13.html","第十三章 唐宋两朝之道教"],["l","p14.html","第十四章 道教之流传海外"],["l","p15.html","第十五章 道教经典之编纂与焚毁"],["l","p16.html","第十六章 道教之分派"],["l","p17.html","第十七章 明清时代之道教"],["l","p18.html","第十八章 现在之《道藏》与《辑要》"],["l","p19.html","第十九章 宫观及道徒"],["l","p20.html","第二十章 结论"],["l","p21.html","中国学者的第一部完整的《中国道教史》——读傅勤家《中国道教史》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
