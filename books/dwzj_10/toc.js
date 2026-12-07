(function(){var D=[["l","p01.html","第一章 艰难时世"],["l","p02.html","第二章 家世疑云"],["l","p03.html","第三章 多事之秋"],["l","p04.html","第四章 政变建隋"],["l","p05.html","第五章 除旧布新"],["l","p06.html","第六章 御侮安邦"],["l","p07.html","第七章 开皇之治"],["l","p08.html","第八章 君臣之间"],["l","p09.html","第九章 统一大业"],["l","p10.html","第十章 偃武修文"],["l","p11.html","第十一章 太平志逸"],["l","p12.html","第十二章 家族纷争"],["l","p13.html","第十三章 苍凉晚景"],["l","p14.html","隋文帝年表"],["l","p15.html","引用地名一览表"],["l","p16.html","主要引用论著目录"],["l","p17.html","余言"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
