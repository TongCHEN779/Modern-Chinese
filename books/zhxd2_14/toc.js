(function(){var D=[["l","p01.html","自序"],["l","p02.html","第一章 知识之由来"],["l","p03.html","第二章 知识之性质"],["l","p04.html","第三章 知识之切否"],["l","p05.html","第四章 知识之标准"],["l","p06.html","第五章 认识的多元论"],["l","p07.html","多元认识论重述"],["l","p08.html","张东荪先生学术年表"],["l","p09.html","张东荪的“知识学”与“新子学时代”"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
