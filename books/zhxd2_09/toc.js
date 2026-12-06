(function(){var D=[["l","p01.html","史原第一"],["l","p02.html","史权第二"],["l","p03.html","附：汉之尚书"],["l","p04.html","史统第三"],["l","p05.html","史联第四"],["l","p06.html","史德第五"],["l","p07.html","史识第六"],["l","p08.html","史义第七"],["l","p09.html","史例第八"],["l","p10.html","史术第九"],["l","p11.html","史化第十"],["l","p12.html","柳诒徵先生学术年表"],["l","p13.html","揭开“现代”的遮蔽，走向对传统理解的澄明"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
