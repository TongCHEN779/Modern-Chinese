(function(){var D=[["l","p001.html","小传"],["l","p002.html","序"],["l","p003.html","夏娃——可是……可是"],["l","p004.html","零公里处"],["l","p005.html","新忏悔录"],["l","p006.html","海边也是一个世界"],["l","p007.html","冈底斯的诱惑"],["l","p008.html","西海的无帆船"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
