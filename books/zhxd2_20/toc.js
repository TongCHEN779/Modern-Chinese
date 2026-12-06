(function(){var D=[["g","第一编 感性"],["l","p01.html","第一章 感性自身的形式"],["l","p02.html","第二章 空间、时间"],["g","第二编 知性"],["l","p03.html","第三章 知性的形式：范畴"],["l","p04.html","第四章 什么是对范畴的先验演绎？"],["l","p05.html","第五章 范畴的先验演绎"],["l","p06.html","第六章 范型的中介作用"],["l","p07.html","第七章 范畴的运用于可能经验：自然科学的基本原则“先验原则”"],["l","p08.html","后记"],["l","p09.html","附录 总体方面的设想、计划、方针等"],["l","p10.html","齐良骥先生学术年表"],["l","p11.html","重读《康德的知识学》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
