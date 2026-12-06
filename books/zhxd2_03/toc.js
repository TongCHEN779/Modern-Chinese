(function(){var D=[["g","现代中国文学史"],["l","p01.html","四版增订识语"],["l","p02.html","序"],["l","p03.html","绪论"],["l","p04.html","编首"],["g","上编 古文学"],["l","p05.html","一文·魏晋文"],["l","p06.html","一文·骈文"],["l","p07.html","一文·散文"],["l","p08.html","二诗·中晚唐诗"],["l","p09.html","二诗·宋诗"],["l","p10.html","三词"],["l","p11.html","四曲"],["g","下编 新文学"],["l","p12.html","新民体"],["l","p13.html","逻辑文"],["l","p14.html","白话文"],["g","现代中国文学史"],["l","p15.html","跋"],["g","明代文学"],["l","p16.html","自序"],["l","p17.html","第一章 文"],["l","p18.html","第二章 诗附词"],["l","p19.html","第三章 曲"],["l","p20.html","第四章 八股文"],["g","附录"],["l","p21.html","钱基博先生学术年表"],["l","p22.html","昭明师法，穷原竟委——钱基博的文学史写作"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
