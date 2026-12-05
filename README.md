# Hotel datasets and attribution

## Booking records

`hotel_bookings.csv` contains 119,390 bookings and 32 columns from two Portuguese hotels.
Arrivals span 1 July 2015 to 31 August 2017. The local combined CSV is distributed through
[Jesse Mostipak's Kaggle dataset](https://www.kaggle.com/datasets/jessemostipak/hotel-booking-demand).
The original hotel datasets are described in the authors' open-access data article.

Antonio, N., de Almeida, A., & Nunes, L. (2019). Hotel booking demand datasets.
*Data in Brief, 22*, 41–49. https://doi.org/10.1016/j.dib.2018.11.126

The original article and attached data are published under CC BY 4.0. Original publication:
https://pmc.ncbi.nlm.nih.gov/articles/PMC6297060/

## Customer profiles

`HotelCustomersDataset.xlsx` contains 83,590 customer profiles and 31 original columns.
The loader excludes NameHash and DocIDHash, retaining 29 columns for preparation. No profile
identifier values are shown in the notebook or summary tables. The original unmodified workbook
is retained for reproducibility. The publisher describes three years of customer history in a
Lisbon hotel. This is a profile-level historical summary.

Antonio, N., de Almeida, A., & Nunes, L. (2020). A hotel's customers personal, behavioral,
demographic, and geographic dataset from Lisbon, Portugal (2015–2018).
*Data in Brief, 33*, 106583. https://doi.org/10.1016/j.dib.2020.106583

Original dataset, version 1, licensed CC BY 4.0:
https://data.mendeley.com/datasets/j83f5fsh6c/1

Kaggle distribution: https://www.kaggle.com/datasets/nantonio/a-hotels-customers-dataset

## Integrity and reuse

Both bundled files are byte-for-byte copies of the locally downloaded inputs. No changes to
their contents were made for this repository. Derived fields, exclusions and aggregation are
documented separately in the code and analysis outputs. Preserve source attribution and the
applicable CC BY 4.0 terms when redistributing the datasets:
https://creativecommons.org/licenses/by/4.0/

| File | Bytes | SHA-256 |
|---|---:|---|
| hotel_bookings.csv | 16855599 | 7c2ae42a7353905ea136e5c2287f17c92c5435826598bfbb8491c6f0c7b1fc06 |
| HotelCustomersDataset.xlsx | 17443470 | b57f10906842e359396fa64466e3e5118435cb66c4e56d28dd8f07af3d51c8c2 |

If a new download differs from these hashes, investigate its version and schema before using
the supplied numerical comparisons. Both sources are analysed separately. No common customer
key or common hotel identity has been verified.
