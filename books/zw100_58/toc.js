(function(){var D=[["l","p001.html","组织部来了个年轻人"],["l","p002.html","《组织部来了个年轻人》琐谈"],["l","p003.html","自传断片：组织部来了个年轻人"],["l","p004.html","文学与我"],["l","p005.html","毛泽东五谈王蒙《组织部新来的青年人》（节选）"],["l","p006.html","王蒙创作年表"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
