(function(){var D=[["l","p01.html","自序"],["l","p02.html","朱元璋年表"],["l","p03.html","第一章 流浪青年"],["l","p04.html","第二章 红军大帅"],["l","p05.html","第三章 从吴国公到吴王"],["l","p06.html","第四章 开国皇帝"],["l","p07.html","第五章 政权的支柱"],["l","p08.html","第六章 社会生产力的发展"],["l","p09.html","第七章 统治阶级的内部矛盾"],["l","p10.html","第八章 家庭生活"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
