(function(){var D=[["l","p01.html","第一章 何谓“俗文学”"],["l","p02.html","第二章 古代的歌谣"],["l","p03.html","第三章 汉代的俗文学"],["l","p04.html","第四章 六朝的民歌"],["l","p05.html","第五章 唐代的民间歌赋"],["l","p06.html","第六章 变文"],["l","p07.html","第七章 宋金的“杂剧”词"],["l","p08.html","第八章 鼓子词与诸宫调"],["l","p09.html","第九章 元代的散曲"],["l","p10.html","第十章 明代的民歌"],["l","p11.html","第十一章 宝卷"],["l","p12.html","第十二章 弹词"],["l","p13.html","第十三章 鼓词与子弟书"],["l","p14.html","第十四章 清代的民歌"],["l","p15.html","郑振铎先生学术年表"],["l","p16.html","郑振铎与《中国俗文学史》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
