(function(){var D=[["l","p001.html","中文版序"],["l","p002.html","前言"],["g","第一部分 艰难时世"],["l","p003.html","第一章 劳作中的妇女"],["l","p004.html","第二章 供养问题"],["g","第二部分 街头巷尾"],["l","p005.html","第三章 大杂院小社会"],["l","p006.html","第四章 重婚的考量"],["g","第三部分 游走城乡"],["l","p007.html","第五章 人口流动与生存手段"],["l","p008.html","第六章 流动的秩序"],["l","p009.html","结论"],["l","p010.html","参考文献"],["l","p011.html","致谢"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
