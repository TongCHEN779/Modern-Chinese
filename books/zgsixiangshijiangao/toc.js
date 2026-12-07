(function(){var D=[["l","p01.html","内容提要"],["l","p02.html","前言"],["l","p03.html","第一讲 中国思想的起源"],["l","p04.html","第二讲 中国思想的元典"],["l","p05.html","第三讲 中国思想的百家争鸣"],["l","p06.html","第四讲 中国思想的儒家因素（上）"],["l","p07.html","第五讲 中国思想的儒家因素（下）"],["l","p08.html","第六讲 中国思想的道家因素（上）"],["l","p09.html","第七讲 中国思想的道家因素（下）"],["l","p10.html","第八讲 中国思想的外来因素（上）"],["l","p11.html","第九讲 中国思想的外来因素（下）"],["l","p12.html","附录：上海大学中国古代思想史课程近年试题暨参考答案"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
