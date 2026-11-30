# Hypotheses for the 50 clusters with the highest Stouffer Z

## 1. Cluster 1399: biomaterial_provider (varied)
Z = 12.44 · 9 BioProjects · q = 6.4e-32 · heterogeneity p = 3e-23 · consistency = 0.99 · fails filter

**Unified hypothesis:** The metadata categories in these projects are acting mainly as proxies for differences in sample composition and collection or sequencing workflows. In particular, they may distinguish samples with different abundances of fungi or protists—and different proportions of those hosts carrying Totiviridae—so viral abundance is higher in some groups and lower in others. The labels themselves need not affect viral abundance, and technical differences such as sample type, read depth, or processing batch could also contribute. Because the findings come from different projects and the comparisons point in both directions, this is a common explanation to test, not evidence of one shared causal effect.

## 2. Cluster 45: tissue (varied)
Z = 10.94 · 18 BioProjects · q = 1.5e-24 · heterogeneity p = 2.3e-14 · consistency = 0.96 · fails filter

**Cluster-level hypothesis:** Tissue-metadata status is acting as a proxy for differences in sample composition and study design, rather than directly influencing Totiviridae abundance. Across many projects, samples with missing tissue annotations may be more likely to include mixed, cultured, environmental, or microbe-rich material containing fungi or protists—the usual hosts of many Totiviridae—or to come from studies and protocols that recover more microbial RNA. Samples labeled with a specific tissue may more often be host-focused, diluting that signal.

This is a testable explanation, not a causal conclusion. The opposite-direction findings—including the *Whole* group in PRJEB2965—suggest the pattern is not universal and may depend on project-specific hosts, sample types, and sequencing methods. Comparing samples within projects while accounting for host, sample source, fungal/protist abundance, and library protocol would help test it.

## 3. Cluster 222: age (varied)
Z = 10.91 · 11 BioProjects · q = 1.6e-24 · heterogeneity p = 6e-21 · consistency = 0.96 · fails filter

**Unifying hypothesis:** Early-life changes in microbial communities—including the fungi or other eukaryotic hosts that carry Totiviridae—may create age- and body-site-specific windows in which totiviridae-associated sequences are more abundant. As infants’ gut and oral communities develop and respond to feeding, environmental exposure, and other factors, the abundance of those hosts may rise or fall, changing the measured Totiviridae signal without implying that the viruses infect the infants themselves. This could account for higher signals in several infant age groups and the lower signal in newborn-associated samples.

This is a hypothesis about a shared ecological pattern, not evidence of a consistent age effect: the findings come from different BioProjects, sample types, and comparisons, and their “other” groups differ. Study, sequencing, and processing differences could also explain some or all of the cluster. Testing the hypothesis would require comparable samples across ages, adjustment for study and sample type, and measurement of Totiviridae alongside their potential hosts.

## 4. Cluster 2865: donor_id (varied)
Z = 10.51 · 4 BioProjects · q = 1e-22 · heterogeneity p = 3.7e-16 · consistency = 1.00 · fails filter

A unifying hypothesis is that the reported differences in Totiviridae abundance mainly reflect variation in the amount or composition of fungal (or other eukaryotic microbial) material in the samples, rather than differences in human infection. Donor-linked metadata may track which tissues, cultures, collection conditions, or sequencing batches contributed that host material. This could explain the repeated higher signal for ENCDO956IXV, the lower signal for ENCDO469XMJ, and the smaller difference for ENCDO575EGL; the `donor_attrib=11` result may reflect a similar but currently uninterpretable grouping.

This remains a hypothesis: the findings are observational, and some metadata labels may be redundant or confounded. It could be tested by checking whether Totiviridae reads covary with fungal reads and whether the associations persist after matching or adjusting for sample type, batch, and other technical factors.

## 5. Cluster 3855: age (varied)
Z = 10.14 · 6 BioProjects · q = 3.5e-21 · heterogeneity p = 4.2e-18 · consistency = 0.95 · fails filter

**Unified hypothesis:** Across these studies, Totiviridae abundance mainly reflects how much Totiviridae-bearing fungal material enters a sample, rather than infection of the mammalian cells named in its metadata. Samples that include primary-cell material or an *Aspergillus fumigatus* experimental component may carry more fungal cells or associated material, while some more controlled cultured-cell preparations may carry less. The modest iMNC difference could reflect the same variation, or simply study and processing differences.

This is a hypothesis, not evidence that the cell types themselves determine viral abundance. Sample composition, fungal-read co-occurrence, and study or batch effects would need to be examined to test it.

## 6. Cluster 157: cell_line (varied)
Z = 9.54 · 15 BioProjects · q = 1.1e-18 · heterogeneity p = 4.6e-08 · consistency = 0.97 · fails filter

A unifying hypothesis is that **`cell_line_attrib` is acting mainly as a proxy for differences in sample composition and study workflow, rather than directly influencing Totiviridae abundance**. Across projects, missing or specific cell-line labels may correspond to different mixes of cultured cells, fungal or other microbial material, and library-preparation or sequencing practices. Because many Totiviridae are associated with fungi, variation in fungal material—and in how it is captured or normalized—could shift their measured abundance. This could produce higher averages in either the labeled or unlabeled group depending on the project; a few high-abundance samples may also strongly affect some means.

This remains a hypothesis: `None` or `-` may mean only that metadata was not reported, and the findings do not establish a consistent direction or a causal cell-line effect. Comparing samples within studies and sample types, while checking fungal reads, sequencing methods, and outliers, would help evaluate it.

## 7. Cluster 141: carbon_source (varied)
Z = 9.20 · 13 BioProjects · q = 2.1e-17 · heterogeneity p = 4.5e-15 · consistency = 0.93 · fails filter

**Unified hypothesis:** Carbohydrate-related conditions alter the abundance and composition of Totiviridae-carrying fungal hosts—and possibly the viral load within those hosts—so samples associated with sugars or particular growth conditions often contain more detected Totiviridae. The effect would be **host- and context-dependent**, rather than a direct, uniform effect of sugar on the viruses: a substrate could favor infected fungi in one system but favor uninfected or less-susceptible hosts in another, potentially explaining the lower mean in Finding 6.

This is a hypothesis, not evidence of causation. The findings span different projects and measurement scales, and their associations could also reflect sample composition, sequencing, or other study-specific factors. Testing the hypothesis would require matched experiments that measure fungal host abundance and community composition alongside absolute Totiviridae levels, ideally estimating viral abundance per host as well as total abundance.

## 8. Cluster 7: by4741
Z = 8.87 · 21 BioProjects · q = 3.8e-16 · heterogeneity p = 0.00044 · consistency = 1.00 · fails filter

**Cluster-level hypothesis:** Laboratory *Saccharomyces cerevisiae* lineages—especially BY4741 and related BY strains—are more often descended from stocks already carrying persistent totiviruses, or are maintained under conditions that allow those viruses to persist. Because totiviruses can be inherited within yeast cultures, this shared stock and propagation history could produce elevated viral abundance across many BioProjects. The pattern need not mean that BY4741 genetics directly causes higher abundance; strain background may contribute, but study, batch, and sequencing differences could also explain some of the variation.

A useful test would be to compare independently sourced BY strains and other yeast strains under matched culture and sequencing conditions, while accounting for study and batch and confirming viral presence with targeted assays.

## 9. Cluster 262: adult
Z = 8.50 · 14 BioProjects · q = 9.2e-15 · heterogeneity p = 9.1e-07 · consistency = 1.00 · fails filter

**Unified hypothesis:** As organisms reach adulthood, developmental changes in diet, habitat, physiology, or reproduction—and simply having had more time for environmental exposure—shift their associated fungal or protist communities. If those communities contain Totiviridae-carrying hosts, their increased abundance or altered composition could raise Totiviridae sequence levels in adult samples. The signal would therefore reflect changes in the viruses’ microbial hosts, not necessarily infection of the sampled organism itself.

This hypothesis fits the recurring adult-associated pattern across projects, but the findings are associations and may also reflect differences in sample type, species, sequencing, or study design. Testing it would require comparing adults and non-adults within matched studies and sample types, while measuring potential fungal or protist hosts.

## 10. Cluster 1383: control
Z = 8.40 · 9 BioProjects · q = 1.9e-14 · heterogeneity p = 3.4e-09 · consistency = 1.00 · fails filter

A unifying hypothesis is that **control samples tend to contain more abundant or different fungal (and possibly other eukaryotic) host communities that support Totiviridae**, while disease, experimental conditions, or associated treatments alter those communities and reduce the amount of detectable viral sequence. Thus, Totiviridae abundance may be tracking shifts in host abundance or composition rather than directly affecting health or experimental outcomes.

This is a hypothesis, not a causal conclusion. The repeated control-associated pattern could also arise from study-specific differences in sample type, sequencing, processing, or normalization; the reported values should not be compared directly across projects. Testing the hypothesis would require assessing fungal-host abundance and composition within each project and checking whether the Totiviridae association persists after accounting for those factors and study design.

## 11. Cluster 7944: 2013-06-03
Z = 8.39 · 2 BioProjects · q = 1.9e-14 · heterogeneity p = 5.4e-08 · consistency = 1.00 · fails filter

A unifying hypothesis is that, in both BioProjects, the samples collected on the flagged date represent a particular sampling or processing cohort that differed from the rest—for example, in site, sample type, host community, or sequencing workflow. If those cohorts contained more Totiviridae hosts, such as fungi or protists, or were processed in a way that yielded higher estimated abundance, they could show elevated mean Totiviridae concentrations. The two dates need not be biologically or temporally connected; collection date may simply mark the relevant cohort in each project. This could be tested by comparing samples within each project after accounting for site, sample type, host abundance, sequencing depth, and batch.

## 12. Cluster 7702: 10:00
Z = 8.33 · 2 BioProjects · q = 3.1e-14 · heterogeneity p = 2.1e-10 · consistency = 0.98 · fails filter

A unifying hypothesis is that **recorded collection time acts mainly as a proxy for study-specific sampling context**, rather than having one consistent effect on totiviridae abundance. In each BioProject, samples collected at the specified time may disproportionately represent particular sites, sample types, host communities, or processing batches. If those contexts differ in the abundance of totiviridae-carrying fungi or protozoa, they could produce the observed differences—and opposite directions across projects. Thus, the time labels may mark different contexts in the two studies, not a shared time-of-day effect.

## 13. Cluster 1385: geo_loc_name (varied)
Z = 8.31 · 9 BioProjects · q = 3.4e-14 · heterogeneity p = 3e-18 · consistency = 0.82 · fails filter

**Unified hypothesis:** Across these BioProjects, the metadata patterns are proxies for differences in sample composition and study or processing workflows—not direct causes of Totiviridae abundance. Because Totiviridae are often associated with fungi and other eukaryotic hosts, groups that contain more host material or whose protocols recover viral RNA more effectively may show higher measured abundance; groups with less such material or poorer recovery may show lower abundance. Which group is higher can therefore vary by project, explaining why missing metadata is associated with increases in some findings and decreases in others. The unusually high value in the Georgia SARS-CoV-2 group could likewise reflect a project-specific sample or processing batch, or a small number of high-abundance samples.

This hypothesis predicts that the associations will weaken or differ after comparing samples within the same study, sample type, and processing workflow, and after accounting for fungal abundance and sequencing depth. It remains a hypothesis, not evidence that missing metadata—or any listed attribute—causes the differences.

## 14. Cluster 4755: geo_loc_name (varied)
Z = 8.25 · 6 BioProjects · q = 5.4e-14 · heterogeneity p = 3.9e-11 · consistency = 0.98 · fails filter

A unifying hypothesis is that these metadata patterns are **markers of different sample and study strata**, rather than direct determinants of Totiviridae abundance. Missing or unusual fields may identify particular sample types, host communities, collection practices, or sequencing and processing workflows. Because Totiviridae detection depends on whether relevant eukaryotic hosts—especially fungi—are present and on how samples are prepared and sequenced, those differences could produce higher or lower measured abundance in different BioProjects. This also explains why the direction of the association varies across findings: each metadata pattern may proxy a different mix of samples or methods.

This hypothesis predicts that the associations should weaken when comparisons are made within studies or after accounting for host composition, sample type, sequencing depth, and laboratory protocol. The findings alone do not show that metadata availability, or any listed attribute itself, causes the abundance differences.

## 15. Cluster 1817: cell_type (varied)
Z = 8.14 · 8 BioProjects · q = 1.3e-13 · heterogeneity p = 1.4e-10 · consistency = 1.00 · fails filter

**Unifying hypothesis:** The higher Totiviridae signal in these neuron- and brain-region–labeled samples reflects co-sampled fungal or other eukaryotic microbial material carrying totiviruses, rather than Totiviridae infecting neurons. Neuron-focused workflows—such as cell culture, cell isolation, or tissue dissection—may differ in ways that increase the recovery of this material, or the signal may be concentrated in particular processing or sequencing batches. This could explain the recurring association across distinct neuronal labels and BioProjects without implying that neuron identity itself causes the increase.

This remains a hypothesis: the reported group means do not establish statistical reliability or a causal effect. It predicts that Totiviridae reads should co-vary with fungal or protist markers, culture or processing batches, or relevant controls, and that the associations may weaken after accounting for those factors.

## 16. Cluster 7348: culture_condition (varied)
Z = 8.13 · 3 BioProjects · q = 1.4e-13 · heterogeneity p = 6.6e-10 · consistency = 1.00 · fails filter

_(empty response)_

## 17. Cluster 194: taxonomy_name (varied)
Z = 7.74 · 12 BioProjects · q = 2.6e-12 · heterogeneity p = 1.5e-06 · consistency = 0.85 · fails filter

A unifying hypothesis is that much of the Totiviridae signal in this cluster comes from **persistent yeast-associated viruses—particularly viruses carried by *Saccharomyces cerevisiae*—and varies with how much virus-carrying yeast or yeast-derived RNA each sample contains**. Direct yeast samples, yeast-enriched RNA preparations, and samples pooled with *S. cerevisiae* could therefore show elevated signal, while differences among strains, infection status, sample composition, and library or sequencing methods could produce weaker or even lower signal in some yeast-labeled groups.

This is a hypothesis, not evidence that *S. cerevisiae* caused the observed differences. The findings come from different BioProjects and use different metadata contrasts, so they may reflect study-specific sampling or measurement effects rather than one consistent biological effect. A useful test would be to verify whether the viral reads match known yeast-associated totiviruses and whether their abundance tracks yeast abundance or infection status within samples processed using comparable methods.

## 18. Cluster 740: dev_stage (varied)
Z = 7.66 · 10 BioProjects · q = 4.9e-12 · heterogeneity p = 4.8e-13 · consistency = 0.87 · fails filter

**Unified hypothesis:** Culture and post-inoculation progression changes the abundance and physiological state of the fungi or other eukaryotic hosts that carry Totiviridae. These host-community shifts—and possibly changes in viral replication within hosts—could produce stage-dependent, sometimes non-monotonic changes in measured Totiviridae concentration. Depending on the host and experimental system, some stages may reduce the number or activity of virus-bearing hosts, while others may favor their growth or viral accumulation. This could account for increases at some time points and decreases at others without implying one consistent direction across studies.

This is a hypothesis, not evidence that time or inoculation caused the differences. The findings come from different BioProjects and may also reflect differences in host species, sample composition, sequencing, or normalization. Testing the hypothesis would require within-study time courses that measure Totiviridae alongside likely host abundance and account for technical and batch effects.

## 19. Cluster 668: biomaterial_provider (varied)
Z = 7.58 · 9 BioProjects · q = 8.6e-12 · heterogeneity p = 2.9e-09 · consistency = 0.98 · fails filter

**Unified hypothesis:** The provider-related metadata fields are acting mainly as proxies for differences in study design, sample provenance, host composition, and sequencing or processing workflows—not as biological factors that directly alter Totiviridae abundance. Because Totiviridae detection depends on the presence of suitable hosts, such as fungi, and on how viral material is recovered and measured, these differences could shift observed abundance in either direction across projects. The mixed directions are therefore consistent with project-specific confounding rather than one universal effect of missing provider metadata. The red-soil finding may also reflect ambiguity about whether the recorded value describes provenance or a treatment.

This hypothesis could be assessed by comparing samples within projects and matched sample or host types, accounting for fungal abundance, library preparation, sequencing depth, and abundance normalization. The reported associations alone do not establish causation.

## 20. Cluster 505: age (varied)
Z = 7.50 · 12 BioProjects · q = 1.5e-11 · heterogeneity p = 2.4e-07 · consistency = 0.99 · fails filter

A unifying hypothesis is that **missing or incomplete metadata is a marker of study and sample composition, not a biological cause of altered Totiviridae abundance**. Across BioProjects, samples with missing age, host, or other attributes may differ from fully annotated samples in specimen type, host, fungal or other eukaryotic microbial content, and sequencing or normalization methods. Because many Totiviridae are associated with fungi, differences in the abundance of their hosts—or in how samples were collected and processed—could produce the observed Totiviridae differences. The mostly higher means in metadata-missing groups need not have the same explanation in every project; the opposite direction in Finding 4 is compatible with project-specific cohort composition.

This hypothesis could be assessed by comparing samples within projects and sample types, accounting for host, fungal abundance, sequencing depth, and protocol. The reported associations alone do not establish that missing metadata—or age itself—causes a change in Totiviridae abundance.

## 21. Cluster 2149: biomaterial_provider (varied)
Z = 7.24 · 8 BioProjects · q = 1e-10 · heterogeneity p = 2.6e-06 · consistency = 0.97 · fails filter

A unifying hypothesis is that these metadata patterns are **proxies for differences in sample composition and study workflow**, not direct causes of Totiviridae abundance. Across BioProjects, metadata completeness or particular attribute values may distinguish different hosts, tissues, culture or mixed-sample types, and RNA extraction or sequencing protocols. Samples containing more fungi or other Totiviridae hosts—or processed in ways that recover their viral RNA more effectively—could show higher measured abundance. Because those underlying differences vary by project, the associated group can have either higher or lower abundance, as these findings show.

This hypothesis could be tested by comparing samples within the same study and workflow while accounting for host and sample type, fungal/protist abundance, and sequencing depth. It does not predict that missing metadata itself raises or lowers Totiviridae abundance.

## 22. Cluster 2775: male
Z = 7.11 · 7 BioProjects · q = 2.5e-10 · heterogeneity p = 1.5e-06 · consistency = 1.00 · fails filter

**Unified hypothesis:** Across these BioProjects, samples labeled male tend to contain—or come from sample and study strata containing—more Totiviridae-hosting fungi, resulting in higher measured Totiviridae abundance. The association would therefore be mainly indirect, reflecting fungal community composition and differences in sample type, study, or processing, rather than Totiviridae infecting people or a direct effect of sex. Variation in the size of the association, including the exceptionally large mean in PRJNA637317, could arise from different fungal communities or a small number of high-abundance samples.

This predicts that the male-associated difference should shrink when comparing similar sample types within studies and accounting for fungal abundance, sequencing factors, and outliers. It does not establish that sex causes the difference.

## 23. Cluster 8527: wa
Z = 7.09 · 2 BioProjects · q = 2.8e-10 · heterogeneity p = 3.1e-05 · consistency = 1.00 · fails filter

A single hypothesis is that **some Washington wastewater catchments in both BioProjects receive or retain more material from fungal or other eukaryotic hosts associated with totiviridae**, resulting in higher detected totiviridae abundance. Shared regional or catchment conditions—such as land use, climate, sewer characteristics, or local inputs—could contribute, with jurisdiction serving as a proxy rather than a cause. The similar direction of the association across two projects is consistent with this possibility, but differences in sampling, sequencing, normalization, and unusually high samples could also explain it. Comparing normalized, date- and site-matched samples and checking whether totiviridae levels track host-associated signals would help evaluate the hypothesis.

## 24. Cluster 53: disease (varied)
Z = 6.92 · 18 BioProjects · q = 8.1e-10 · heterogeneity p = 0.011 · consistency = 0.97 · fails filter

**Unified hypothesis:** Across these BioProjects, missing disease or infection metadata is a marker of differences in study and sample composition—not evidence that samples were disease-free. Groups with missing fields may more often include sample types, host communities, or sequencing workflows that capture more fungi and other Totiviridae hosts, yielding higher measured Totiviridae abundance. The recurring association could therefore arise from host availability and study-specific sampling or measurement differences rather than from disease status itself; the opposite pattern in Finding 3 may reflect a different mix of samples in that project.

This hypothesis could be tested by comparing samples within the same study and sample type, while accounting for host, fungal abundance, sequencing depth, and processing methods.

## 25. Cluster 758: isolation_source (varied)
Z = 6.92 · 11 BioProjects · q = 8.1e-10 · heterogeneity p = 3e-14 · consistency = 0.75 · fails filter

**Unified hypothesis:** Totiviridae abundance in these studies is driven mainly by the abundance of infected fungal or protist hosts in each sample, and sediment-related metadata act as imperfect proxies for the conditions that shape those host communities. Organic matter, depth, season, geochemistry, and associations with animals could favor suitable hosts in some sediments but limit them in others. This could explain why several sediment-associated groups have higher Totiviridae means, while other sediment groups—including the Carnoulès and PRJNA848245 samples—have lower means. The *Scoloplos* association could likewise reflect sediment-associated microbes carried with the worms rather than infection of the worms themselves.

This is a hypothesis, not evidence that sediment causes the differences. Study-specific sampling and sequencing methods could also affect the measured abundance. Testing it would require comparing host abundance and environmental conditions across samples while accounting for study and technical factors.

## 26. Cluster 2701: collection_date (varied)
Z = 6.91 · 7 BioProjects · q = 8.8e-10 · heterogeneity p = 7.3e-05 · consistency = 1.00 · fails filter

A unifying hypothesis is that, in each BioProject, the flagged collection date marks a particular sample cohort—not a causal effect of the date itself. Those cohorts may contain more Totiviridae-hosting fungi or other eukaryotes, or may share sampling and sequencing procedures that affect detection. Either difference could raise measured Totiviridae abundance relative to the other samples in that project.

Because the dates and projects differ, this pattern need not reflect one shared calendar-time event. It may instead be a recurring cohort-composition or technical-batch effect. Comparing host and sample types, locations, sequencing depth, and processing methods within each project would help distinguish these possibilities. The reported means alone do not establish which explanation is responsible.

## 27. Cluster 1404: None
Z = 6.87 · 9 BioProjects · q = 1.1e-09 · heterogeneity p = 1.7e-05 · consistency = 0.97 · fails filter

A unifying hypothesis is that **`strain_attrib=None` is a marker of study-specific sample composition and workflow, rather than a biological cause of Totiviridae abundance**. Across most BioProjects, samples lacking a strain label may contain more fungal or protist host material, or come from sample types and preparation methods that yield more Totiviridae signal, explaining their higher means. The opposite result in PRJNA88989 could arise where strain-labeled samples are instead enriched for cultured, Totiviridae-infected hosts.

Thus, the association may recur across projects while its direction varies with each project’s hosts, sample types, and methods. Comparing labeled and unlabeled samples within the same host, sample type, and study—and accounting for sequencing and normalization—would help evaluate this hypothesis. The findings do not show that missing strain metadata itself changes viral abundance.

## 28. Cluster 64: isolate (varied)
Z = 6.84 · 17 BioProjects · q = 1.3e-09 · heterogeneity p = 5.5e-07 · consistency = 0.94 · fails filter

**Unified hypothesis:** Across these BioProjects, isolate and related metadata fields may be acting as markers of different sampling and sequencing regimes, rather than directly affecting Totiviridae abundance. Samples with missing, “not collected,” or non-applicable isolate information may often come from broader, less-purified, or differently processed material that includes Totiviridae-hosting fungi or protists—or from workflows that capture more viral sequence. Samples with recorded isolate information may more often represent targeted or cultured organisms, which can change host composition and the viral signal.

This could explain the recurring higher means in many groups with missing isolate metadata, while differences in hosts, study methods, and sample types could account for findings in the opposite direction. It is a hypothesis, not evidence that missing metadata causes higher abundance; testing it would require comparisons within studies and sample types, accounting for host composition and sequencing methods, and checking whether a few high-abundance samples drive the means.

## 29. Cluster 3365: geo_loc_name (varied)
Z = 6.75 · 6 BioProjects · q = 2.5e-09 · heterogeneity p = 2.6e-08 · consistency = 0.94 · fails filter

A unifying hypothesis is that these location-associated differences mostly reflect **which sample types and fungal-host communities were represented in each BioProject**, rather than a consistent effect of geography on Totiviridae. Because many Totiviridae are associated with fungi, samples containing more abundant or more frequently infected fungal hosts—such as particular foods, fermented products, or environments—could have higher viral abundance. The mix of those samples may differ by location label and study, producing higher means for Washington in some projects but lower means in another, and lower means for the Washington, DC and Virginia groups.

This remains a hypothesis: sample type, host abundance, sequencing depth, and study-specific methods could all contribute. Testing it would require comparisons within matched sample types and studies, while accounting for fungal abundance and sequencing depth.

## 30. Cluster 1983: male
Z = 6.73 · 8 BioProjects · q = 2.7e-09 · heterogeneity p = 3.2e-15 · consistency = 0.79 · fails filter

A unifying hypothesis is that **sex-associated differences in the fungal or protist hosts of Totiviridae vary across cohorts and sample types**, so Totiviridae abundance can be higher or lower in male-labelled samples depending on the study’s population, developmental stages, body sites, and exposures. The virus signal would therefore change indirectly with the abundance of its hosts, rather than reflecting a consistent direct effect of sex on Totiviridae. Differences in sampling or sequencing could also contribute to the variation. This hypothesis would be testable by comparing groups within matched sample types and studies, while adjusting for relevant metadata and measuring likely Totiviridae hosts.

## 31. Cluster 1418: genotype (varied)
Z = 6.71 · 8 BioProjects · q = 3.1e-09 · heterogeneity p = 0.0001 · consistency = 1.00 · fails filter

**Unified hypothesis:** The diploid-related metadata labels mostly mark differences in host lineage and sampling context, rather than a single causal effect of diploidy on Totiviridae. Diploid-tagged samples may be enriched for fungal or yeast hosts that commonly maintain persistent totiviruses, while host species, strain, experimental conditions, and sequencing practices determine the size—and sometimes the direction—of the observed abundance difference. This could explain why several projects show higher means for diploid-labeled samples, while others show lower means, and why one project has an especially large difference.

This is a hypothesis about the cluster, not evidence that diploidy itself raises or lowers viral abundance. Comparing ploidy groups within the same host species and study, and examining whether a few high-abundance samples drive the means, would help test it.

## 32. Cluster 1566: strain (varied)
Z = 6.66 · 9 BioProjects · q = 4.2e-09 · heterogeneity p = 0.14 · consistency = 1.00 · passes filter

A single hypothesis is that **some CEN.PK yeast lineages or culture stocks carry persistent intracellular totiviruses, and their viral prevalence or load varies across sublineages, laboratories, and culture histories**. Because totiviruses can persist within yeast cells as cultures are propagated, samples from related CEN.PK backgrounds could repeatedly show higher abundance across BioProjects. Differences in the reported means—including the exceptionally high values—could reflect variation in the fraction of infected cultures or viral load in particular stocks or batches.

Under this hypothesis, CEN.PK metadata would be a marker of shared lineage or provenance, not proof that the genotype itself causes increased viral replication. Study, culture, and sequencing differences could also contribute. Comparing independently sourced CEN.PK and non-CEN.PK cultures under matched conditions, with direct totivirus detection and study-aware analysis, would help test the explanation.

## 33. Cluster 8346: nab
Z = 6.42 · 2 BioProjects · q = 2e-08 · heterogeneity p = 0.13 · consistency = 1.00 · passes filter

**Unified hypothesis:** Perturbing NAB-associated RNA regulation—through the *nab4-1* genetic background in one study and RNAi targeting of `nab` in the other—may alter RNA processing, cellular stress responses, or antiviral defenses in ways that favor the persistence or accumulation of Totiviridae, potentially also by changing the abundance or condition of their fungal hosts.

This is a possible shared mechanism, not evidence that the two annotations refer to the same gene or that either perturbation directly affects viral replication. The studies could also differ for unrelated reasons, including host composition, sample type, or sequencing and batch effects.

## 34. Cluster 8594: northwest a&f university  college of animal science and technology
Z = 6.33 · 2 BioProjects · q = 3.2e-08 · heterogeneity p = 7.2e-06 · consistency = 1.00 · fails filter

A unifying hypothesis is that both findings reflect differences in the amount or type of **fungal material** present in the samples, rather than a direct association between Totiviridae and either tarsal tissue or the submitting institution. Tarsi may collect fungi through contact with surfaces, while the samples in the Northwest A&F University project may include animal-associated materials rich in fungal hosts. If those fungi carry Totiviridae, their presence could raise detected viral abundance in both settings.

This remains a hypothesis: tissue type and owner name could instead be proxies for host species, sample type, study design, or sequencing and processing differences. It could be evaluated by testing whether Totiviridae abundance tracks fungal markers and whether the patterns persist after accounting for those factors and sequencing depth.

## 35. Cluster 950: isolation_source (varied)
Z = 6.32 · 9 BioProjects · q = 3.3e-08 · heterogeneity p = 1.1e-21 · consistency = 0.63 · fails filter

A unifying hypothesis is that **the metadata labels in these findings act mainly as proxies for differences in host composition and study or sequencing workflows, rather than reflecting a consistent effect of laboratory status itself**. Totiviridae abundance may vary with the amount and identity of infected fungal or protist material in a sample, while extraction, library preparation, sequencing, and analysis can affect how much viral RNA is detected. Because those factors differ among BioProjects, laboratory-associated samples could have either higher or lower measured abundance in different studies.

This is a hypothesis, not evidence of causation. It could be tested by comparing samples with similar host composition and sample type under comparable sequencing and processing workflows, while accounting for BioProject and other study-level differences.

## 36. Cluster 1150: geo_loc_name (varied)
Z = 6.27 · 6 BioProjects · q = 4.6e-08 · heterogeneity p = 0.00017 · consistency = 1.00 · fails filter

**Unifying hypothesis:** The reported differences mainly reflect which fungal and yeast populations are present—and how abundant their Totiviridae-carrying strains are—rather than a direct effect of any one location, wine type, or culture practice. Wine and fermentation conditions can favor different host communities and strains, some of which may carry or maintain more Totiviridae than others. Thus, categories such as region, starter strain, natural must, or single versus mixed culture may act as proxies for differences in host composition and viral carriage. This could account for both higher and lower means across the findings without implying that viruses spread between strains or that a particular metadata attribute causes the change.

This remains a hypothesis: study design, sequencing depth, sample type, and extreme values could also contribute. It could be tested by comparing matched samples, measuring yeast and fungal abundance and composition, and quantifying Totiviridae relative to host abundance.

## 37. Cluster 6893: tissue (varied)
Z = 6.24 · 3 BioProjects · q = 5.1e-08 · heterogeneity p = 0.00017 · consistency = 1.00 · fails filter

A unifying hypothesis is that **samples without a specific tissue annotation—recorded as “not applicable,” `None`, or `NA`—are disproportionately drawn from fungal-, protist-, or microbe-rich cultures, environmental samples, or mixed-organism material**. Because totiviridae are commonly associated with fungi and some protists, this sample composition could produce higher average abundance across the three BioProjects. Under this hypothesis, the missing or non-applicable tissue label is a marker of sample type or study practices, not a cause of increased abundance. Comparing annotated and unannotated samples within studies and accounting for host, sample source, and sequencing or normalization differences would help evaluate it.

## 38. Cluster 266: molecule (varied)
Z = 6.14 · 13 BioProjects · q = 1e-07 · heterogeneity p = 8e-08 · consistency = 0.94 · fails filter

**Unified hypothesis:** The cluster primarily reflects **library-preparation effects on the relative recovery and detectability of Totiviridae RNA, rather than consistent differences in true viral abundance**. Workflows that deplete abundant rRNA while retaining a broad range of non-ribosomal RNA can make viral reads a larger fraction of a library. Other workflows—such as rRNA-focused or particular stranded-library protocols—may underrepresent Totiviridae RNA, whose double-stranded genomes can be poorly captured by some RNA-selection and library-preparation steps. The resulting measured concentrations could therefore vary substantially across protocols even when underlying viral loads are similar.

The findings are not 14 independent demonstrations of a single protocol effect: metadata labels overlap, and protocols may be confounded with sample type, host, study, and sequencing or normalization choices. Matched samples processed by different workflows, with an absolute or spike-in-normalized viral measurement, would help test this hypothesis.

## 39. Cluster 7266: ena-first-public (varied)
Z = 6.11 · 3 BioProjects · q = 1.1e-07 · heterogeneity p = 5.2e-05 · consistency = 1.00 · fails filter

A unifying hypothesis is that these timestamps mark **archive submission or metadata-update batches**, rather than biological events. In each BioProject, the batch may contain a nonrandom set of samples—such as samples from particular hosts, environments, or study protocols—or samples processed with methods that affect Totiviridae detection. Those differences could produce higher mean abundance in the timestamp-defined groups across all three projects. The timestamps themselves would be markers of sample grouping, not causes of the abundance differences.

This could be tested by comparing the timestamp groups’ study, host, sample type, and sequencing and analysis methods, and checking whether the differences persist after accounting for those factors, sample counts, and unusually high-abundance samples.

## 40. Cluster 282: source_name (varied)
Z = 6.08 · 13 BioProjects · q = 1.4e-07 · heterogeneity p = 0.0065 · consistency = 0.95 · fails filter

**Unified hypothesis:** Many of the W303-derived yeast stocks represented in these BioProjects inherited persistent cytoplasmic totiviruses, such as *Saccharomyces cerevisiae* virus L-A, from virus-positive laboratory lineages. This could make W303-associated samples more likely to show elevated totiviridae abundance across otherwise unrelated studies, without implying that the W303 genotype—or any particular construct—directly causes viral replication. The size and even direction of the difference could vary with the specific stock’s infection history, culture conditions, and sequencing or normalization methods; that variation could account for the lower mean in the 30°C comparison.

This hypothesis predicts that viral presence will track individual stocks or lineages more closely than W303 labels alone, and that some W303 stocks will be virus-negative. Testing it would require matched cultures from independently sourced stocks, direct viral measurements, and controls for study and library-preparation effects.

## 41. Cluster 3060: time (varied)
Z = 5.98 · 7 BioProjects · q = 2.4e-07 · heterogeneity p = 4.3e-07 · consistency = 0.90 · fails filter

**Unified hypothesis:** The time labels are acting as proxies for **study-specific changes in the abundance, activity, or relative representation of Totiviridae-carrying hosts**, rather than indicating a consistent direct effect of elapsed time on the viruses. As host communities and experimental conditions change, the measured Totiviridae signal can rise or fall—even at the same nominal timepoint—because host responses and sample composition differ across studies.

This could accommodate the mixed directions: 48-hour samples have higher signals in some projects but a lower one in another, and 72-hour samples are lower in some projects but slightly higher in another. It remains a hypothesis; differences in sample type, sequencing, or normalization could also contribute. A useful test would compare matched time courses within studies while measuring both Totiviridae and likely host abundance.

## 42. Cluster 8267: a22678 (ub140) + a33366 (ub1007)
Z = 5.98 · 2 BioProjects · q = 2.4e-07 · heterogeneity p = 0.0023 · consistency = 1.00 · fails filter

A unified hypothesis is that **the strain groups associated with higher Totiviridae abundance in both BioProjects are also associated with more abundant or more virus-rich fungal or protist carrier organisms**. The elevated signal could therefore reflect differences in the microbial communities—or in conditions that favor Totiviridae persistence within those carriers—rather than direct infection of the sampled host strains. This is a testable explanation, not evidence of causation; comparing matched samples and accounting for sequencing depth, sample type, batch, and carrier-organism abundance could help evaluate it.

## 43. Cluster 23: heart
Z = 5.89 · 20 BioProjects · q = 3.6e-07 · heterogeneity p = 0.9 · consistency = 1.00 · passes filter

**Unified hypothesis:** Cardiac-labeled samples often contain—or recover during processing—a greater proportion of RNA from fungi or other eukaryotic microbes carrying Totiviridae, rather than Totiviridae replicating in heart cells. The recurring pattern could arise from microbial material associated with the specimens, culture conditions, or shared collection and sequencing workflows; because the measurements may be relative abundances, differences in host RNA or library composition could also increase the apparent signal. This hypothesis does not establish a heart-specific biological effect: testing it would require checking for fungal or protist markers and comparing cardiac with other samples matched by study, host, and processing.

## 44. Cluster 4348: experiment (varied)
Z = 5.86 · 4 BioProjects · q = 4.4e-07 · heterogeneity p = 9.3e-07 · consistency = 0.96 · fails filter

**Unified hypothesis:** Phosphorus conditions influence measured Totiviridae abundance mainly by changing the abundance, composition, or physiology of their fungal hosts, rather than by acting directly on the viruses. The direction of the effect may depend on the host and experimental context: phosphorus stress could favor virus-carrying fungi or viral persistence in some systems, but reduce suitable hosts in others. This could account for the higher means in several low-phosphorus comparisons, the lower mean in the Nan-nong94-156 comparison and the HP field samples, and the especially large difference in the yeast experiment.

This hypothesis does not establish a causal phosphorus effect. The studies use different hosts, samples, and measurement contexts, and their “different attributes” groups may combine unlike conditions. Matched phosphorus comparisons that measure fungal hosts and viral abundance together would help test the shared explanation.

## 45. Cluster 1664: biological_replicate (varied)
Z = 5.81 · 4 BioProjects · q = 5.9e-07 · heterogeneity p = 6.8e-06 · consistency = 0.93 · fails filter

**Unified hypothesis:** The measured Totiviridae abundance primarily reflects how much Totiviridae-carrying fungal or protist material is present in—or detected from—a sample, rather than infection of cattle or humans by Totiviridae. Differences in specimen context and microbial communities, together with sequencing and processing effects, could make metadata categories such as Lassa labels, cattle-feces replicate IDs, and breed or health labels act as proxies for high- or low-detection samples. This could produce the varied directions of association across projects without requiring those labels themselves to cause the differences.

This is a hypothesis, not a demonstrated common cause: the findings span different studies and sample types, and technical effects could account for some or all of the pattern. It could be assessed by testing whether Totiviridae abundance tracks fungal or protist markers within each project, while accounting for specimen type, sequencing depth, and batch.

## 46. Cluster 859: male
Z = 5.79 · 10 BioProjects · q = 6.4e-07 · heterogeneity p = 0.00029 · consistency = 0.96 · fails filter

A unifying hypothesis is that **sex labels are associated—through biology, behavior, or sampling context—with differences in the abundance and composition of fungi or other microbial hosts that carry totiviruses**. Totiviridae reads would then track those host communities rather than reflect direct infection of the sampled people or animals. The effect could point in different directions across BioProjects because the relevant hosts and sample types vary; moreover, “different attributes” may combine several sex or unknown-status categories. Thus, the recurring pattern could arise from sex-associated host ecology, potentially mixed with study and sampling differences, rather than from a uniform direct effect of sex on totiviruses. This remains a hypothesis and would need testing within comparable sample types and studies, while accounting for likely microbial hosts and technical factors.

## 47. Cluster 988: drosophila yakuba
Z = 5.77 · 8 BioProjects · q = 7.3e-07 · heterogeneity p = 0.052 · consistency = 1.00 · passes filter

A unifying hypothesis is that *Drosophila yakuba* samples are more likely to carry or be collected with totiviridae-hosting fungi or other associated microbes than the comparison samples. That could produce the repeated elevation of totiviridae reads across projects without requiring the viruses to infect the flies themselves. The lower signal in *D. santomea* and the hybrid samples could reflect differences in their microbial associations, sampling environments, or sample handling.

This remains a hypothesis: species identity may be correlated with collection site, tissue, or sequencing protocol. Testing it would require checking whether totiviridae abundance co-occurs with fungal or protist reads and whether the pattern holds in matched samples processed under comparable conditions.

## 48. Cluster 1588: insdc_last_update (varied)
Z = 5.73 · 9 BioProjects · q = 8.7e-07 · heterogeneity p = 0.00025 · consistency = 0.95 · fails filter

A unifying hypothesis is that these metadata-defined groups are **proxies for different sample and processing cohorts**, not that the timestamps or titles themselves affect Totiviridae abundance. Within each BioProject, a shared metadata pattern may identify samples that differ from the rest in fungal-host content, specimen type, library preparation, sequencing depth, or analysis pipeline. Those differences could shift detected Totiviridae abundance in either direction; unusually high-abundance samples could also strongly raise a group mean, as may be the case in PRJEB6505.

This hypothesis would be supported if the associations weakened after comparing like samples and accounting for fungal abundance, sequencing and processing factors, and outliers. The findings may also include associations arising by chance from testing many metadata attributes.

## 49. Cluster 3044: geo_loc_name (varied)
Z = 5.60 · 7 BioProjects · q = 1.9e-06 · heterogeneity p = 7.7e-08 · consistency = 0.86 · fails filter

**Unified hypothesis:** The location labels are acting as proxies for differences in sample context and in the communities of fungi or other eukaryotic hosts that carry totiviruses. Where samples contain more totivirus-hosting organisms, detected totiviridae abundance may be higher; where they contain fewer or different hosts, it may be lower. This could explain why some garden or Qinling comparisons show higher means while other Shaanxi or Xi’an comparisons show lower means: the findings need not reflect one consistent province-wide effect.

This is a hypothesis, not evidence that geography caused the differences. Sample type, cohort composition, sequencing, and processing could also contribute. It could be tested by comparing samples within the same studies and sample types, accounting for technical factors, and assessing whether host-community differences explain the totiviridae patterns.

## 50. Cluster 4734: title (varied)
Z = 5.55 · 4 BioProjects · q = 2.3e-06 · heterogeneity p = 0.82 · consistency = 1.00 · passes filter

**Unified hypothesis:** Across these BioProjects, the labels identify particular sample groups that contain a higher abundance of Totiviridae-carrying hosts—especially fungi—or a higher fraction of those hosts infected with totiviruses. That would raise the measured viral signal without requiring the labels themselves to have a causal effect. Because the studies and labels differ, they may each be proxies for distinct sample characteristics; sequencing or processing differences could also contribute.

This could be tested by comparing host abundance and infection prevalence within each study, while accounting for sample type, sequencing depth, normalization, and batch.
