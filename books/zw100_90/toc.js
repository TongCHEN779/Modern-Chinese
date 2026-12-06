(function(){var D=[["l","p001.html","偶然之必要"],["l","p002.html","悬荡"],["l","p003.html","咱俩一块儿去"],["l","p004.html","再见阿郎再见"],["l","p005.html","鸡翎图"],["l","p006.html","新闻锁"],["l","p007.html","将军碑"],["l","p008.html","晨间新闻"],["l","p009.html","长发の假面"],["l","p010.html","自莽林跃出"],["l","p011.html","如果林秀雄"],["l","p012.html","四喜忧国"],["l","p013.html","最后的先知"],["l","p014.html","饥饿"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
