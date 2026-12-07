(function(){var D=[["l","p01.html","绪言"],["l","p02.html","第一章 家世及其青少年时代"],["l","p03.html","第二章 始为封疆大吏"],["l","p04.html","第三章 周旋于曹操袁绍之间"],["l","p05.html","第四章 试图在荆州发展"],["l","p06.html","第五章 实现跨有荆益的既定目标"],["l","p07.html","第六章 自领益州牧"],["l","p08.html","第七章 汉中王"],["l","p09.html","第八章 蜀汉皇帝"],["l","p10.html","第九章 病死白帝城"],["l","p11.html","第十章 折而不挠的一代人物"],["l","p12.html","第十一章 后继乏人"],["l","p13.html","第十二章 《三国演义》是怎样塑造刘备形象的"],["l","p14.html","后记"],["l","p15.html","重印后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
