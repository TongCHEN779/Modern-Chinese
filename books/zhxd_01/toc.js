(function(){var D=[["l","p01.html","重印《马氏文通》序"],["l","p02.html","序"],["l","p03.html","后序"],["l","p04.html","例言"],["l","p05.html","正名卷之一"],["l","p06.html","实字卷之二"],["l","p07.html","实字卷之三"],["l","p08.html","实字卷之四"],["l","p09.html","实字卷之五"],["l","p10.html","实字卷之六"],["l","p11.html","虚字卷之七"],["l","p12.html","虚字卷之八"],["l","p13.html","虚字卷之九"],["l","p14.html","论句读卷之十"],["l","p15.html","编辑后记"],["l","p16.html","马建忠先生学术年表"],["l","p17.html","马建忠与《马氏文通》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
