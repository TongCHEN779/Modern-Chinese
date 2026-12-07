(function(){var D=[["l","p01.html","前言"],["l","p02.html","绪论：西方诗学理论的基石"],["l","p03.html","第一章 要旨、方法与诗性智慧"],["l","p04.html","第二章 道德理想与心灵学说"],["l","p05.html","第三章 心灵诗学的实践准则"],["l","p06.html","第四章 身体诗学的境界与追求"],["l","p07.html","第五章 多维视野中的美善论"],["l","p08.html","第六章 “摹仿论”的喻说与真谛"],["l","p09.html","第七章 为诗辩护与诗化哲学"],["l","p10.html","余论：心灵与城邦的融合"],["l","p11.html","主要参考文献"],["l","p12.html","古希腊术语英汉对照表"],["l","p13.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
