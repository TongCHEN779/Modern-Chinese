(function(){var D=[["l","p01.html","前言"],["l","p02.html","第一章 从皇孙到初政"],["l","p03.html","第二章 排除困挠，“冀为成康”"],["l","p04.html","第三章 乾隆盛世"],["l","p05.html","第四章 从盛入衰的转折年代"],["l","p06.html","第五章 风流天子"],["l","p07.html","附录：乾隆帝弘历年表"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
