(function(){var D=[["l","p01.html","序章 中兴之君 定鼎帝王"],["l","p02.html","第一章 彬彬儒生"],["l","p03.html","第二章 初试锋芒"],["l","p04.html","第三章 独立发展"],["l","p05.html","第四章 称帝定都"],["l","p06.html","第五章 初定天下"],["l","p07.html","第六章 实现统一"],["l","p08.html","第七章 柔道为治"],["l","p09.html","第八章 强化皇权"],["l","p10.html","第九章 经略周边"],["l","p11.html","第十章 晚际岁月"],["l","p12.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
