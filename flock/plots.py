"""Static, editable notebook figures; each plot uses the exported study tables."""
import textwrap
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import StrMethodFormatter
import pandas as pd

BLUE='#27658A'
GOLD='#A66B13'
GRAY='#66717D'


def style():
    plt.rcParams.update({'figure.figsize':(11,5),'figure.dpi':120,'savefig.dpi':180,
      'font.size':11,'axes.titlesize':14,'axes.titleweight':'bold',
      'axes.spines.top':False,'axes.spines.right':False,'axes.grid':False,
      'figure.facecolor':'white','axes.facecolor':'white'})


def bars(frame,label,value,title,xlabel,limit=None,color=BLUE):
    frame=frame.head(limit) if limit else frame
    frame=frame.iloc[::-1]
    fig,ax=plt.subplots(figsize=(12,max(3,0.58*len(frame)+1.6)),layout='constrained')
    labels=['\n'.join(textwrap.wrap(str(x),44)) for x in frame[label]]
    marks=ax.barh(labels,frame[value],color=color)
    ax.bar_label(marks,labels=[f'{x:,.0f}' for x in frame[value]],padding=5,fontsize=10)
    ax.set(xlabel=xlabel,title=title,xlim=(0,max(frame[value].max()*1.18,1)))
    ax.xaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
    ax.grid(axis='x',alpha=.18)
    ax.set_axisbelow(True)
    return fig


def daily(frames):
    data=frames['daily_activity']
    fig,axes=plt.subplots(2,1,figsize=(12,7),layout='constrained')
    for ax,source,group,color,title in [
        (axes[0],'August network audit','Outside',BLUE,'Outside-agency network-audit rows'),
        (axes[1],'Organization audit','Novi',GOLD,'Novi-user organization-audit rows')]:
        part=data[(data.source==source)&(data.agency_group==group)].copy()
        part['local_date']=pd.to_datetime(part.local_date)
        ax.plot(part.local_date,part.rows,color=color,marker='o',markersize=3)
        ax.set(title=title,ylabel='Recorded rows',ylim=(0,None))
        ax.axvspan(pd.Timestamp('2026-08-28'),pd.Timestamp('2026-08-31 23:59:59'),color=GRAY,alpha=.13)
        ax.set_xlim(pd.Timestamp('2026-08-01'),pd.Timestamp('2026-08-31 23:59:59'))
        ax.set_xticks(pd.to_datetime(['2026-08-01','2026-08-07','2026-08-14','2026-08-21','2026-08-28','2026-08-31']))
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
        ax.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
        ax.grid(axis='y',alpha=.2)
    axes[1].set_xlabel('America/Detroit calendar date; shaded dates excluded from primary comparison')
    fig.suptitle('August coverage and daily activity — panels use different vertical scales',fontsize=15,fontweight='bold')
    return fig


def immigration(frames):
    data=frames['immigration_agencies'].iloc[::-1]
    fig,ax=plt.subplots(figsize=(12,7.5),layout='constrained')
    labels=data.org_name
    ax.barh(labels,data.civil_rows,color=GOLD,label='Civil/administrative')
    ax.barh(labels,data.criminal_rows,left=data.civil_rows,color=BLUE,label='Criminal')
    for y,row in enumerate(data.itertuples()):
        ax.text(row.immigration_rows+.4,y,str(row.immigration_rows),va='center')
    ax.set(title='Explicit immigration reasons by outside agency · August 1–27',
      xlabel='Recorded rows with an immigration reason (not confirmed hits)',xlim=(0,max(data.immigration_rows)*1.2))
    ax.legend(loc='lower right')
    ax.grid(axis='x',alpha=.18);ax.set_axisbelow(True)
    return fig


def documentation(frames):
    df=frames['novi_documentation'].copy()
    df['label']=df.case_status+' case / '+df.reason_structure
    return bars(df.sort_values('rows',ascending=False),'label','rows',
      'Novi search documentation · all 834 available organization-audit rows',
      'Recorded rows; reason delimiter is a structural proxy, not a violation finding')


def agreement_chart(frames):
    """Comparable proportions with their own explicit populations and denominators."""
    s=frames['ice_287g_sharing_summary'].set_index('population').loc['Novi sharing outward']
    a=frames['ice_287g_search_summary'].set_index('period').loc['August 1–27']
    totals=[s.agency_rows,a.outside_rows,a.all_immigration_rows]
    roster=[s.roster_matched_agency_rows,a.roster_matched_rows,a.roster_matched_immigration_rows]
    dated=[s.signed_by_snapshot_agency_rows,a.signed_by_search_rows,a.signed_by_search_immigration_rows]
    fig,axes=plt.subplots(1,3,figsize=(13,4.5),layout='constrained',sharey=True)
    titles=['Outward sharing agency labels\nOctober 5 snapshot','Outside network search rows\nAugust 1–27','Immigration-reason rows\nAugust 1–27']
    for ax,title,total,r,d in zip(axes,titles,totals,roster,dated):
        marks=ax.bar(['Roster\nmatch','Signed by\nobservation'],[100*r/total,100*d/total],color=[BLUE,GOLD])
        ax.bar_label(marks,labels=[f'{int(n):,}/{int(total):,}\n({n/total:.1%})' for n in [r,d]],padding=5,fontsize=10)
        ax.set(title=title,ylim=(0,110));ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
    axes[0].set_ylabel('Percent of the stated population')
    fig.suptitle('ICE 287(g) roster linkage · distinct populations, conservative name matches',fontweight='bold')
    return fig
